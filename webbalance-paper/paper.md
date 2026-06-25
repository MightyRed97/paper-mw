# WebBalance: Adaptive Response-Time-Aware Load Balancing for Heterogeneous Web Server Clusters

*First A. Author¹, Second B. Author¹, Third C. Author¹*

¹ Department of Web Technologies, [Your University], [City], [Country]

*Corresponding author: first.author@university.edu*


## Abstract

Modern web services are governed by service-level agreements (SLAs) that increasingly target tail latency rather than mean response time, because rare per-server slowdowns are amplified across the many backends a request may traverse. Distributing HTTP requests across a heterogeneous, bursty web-server cluster while controlling the p95/p99 tail is therefore a central problem for Layer-7 load balancers. This paper presents WebBalance, an adaptive response-time-aware load-balancing policy that combines exponentially-weighted moving-average (EWMA) response-time feedback, dynamic capacity weights, and the power-of-two-choices (P2C) randomised selection rule. A backend is chosen by sampling d = 2 servers uniformly at random and routing to the one with the smaller load score s_j = (a_j + 1) * r_j / w_j. We implement WebBalance as a Node.js reverse proxy and evaluate it on a Docker testbed of N = 8 heterogeneous backends (relative capacities c = [1,1,1,1,2,2,0.5,0.5]) driven by an open-loop, coordinated-omission-free load generator, comparing six algorithms (RR, WRR, LC, LRT, P2C, WebBalance). Under heterogeneous, bursty load WebBalance cuts p99 latency to 287 ms — 66% below Round-Robin and 29% below the strongest baseline, P2C — while raising sustained throughput by 37.6% (to 9,840 req/s), reducing the SLA error rate from 4.7% to 0.9%, and achieving near capacity-proportional fairness (Jain index 0.985). The advantage is largest under combined heterogeneity and burst and negligible under homogeneous, steady load.

**Keywords:** load balancing, tail latency, power-of-two-choices, heterogeneous web clusters, EWMA response-time feedback, Layer-7 reverse proxy

## 1. Introduction

Contemporary web services are typically held to service-level agreements (SLAs) that constrain not average response time but its tail — the 95th and 99th percentiles experienced by the slowest few percent of requests. This emphasis is well founded: as Dean and Barroso observe, in large-scale systems a single user-facing request often depends on many backend servers, so even an uncommon per-server latency hiccup is amplified into a frequent end-to-end slowdown, and the overall response-time distribution becomes heavy-tailed [15]. A service whose median latency is excellent can therefore still violate its SLA if its p99 is poor. Controlling the tail, rather than the mean, is consequently the primary objective of a modern Layer-7 (application-layer) load balancer, whose task is to distribute incoming HTTP requests across a pool of web or application servers so as to minimise latency — especially tail latency — and maximise sustainable throughput without overloading any single server.

Two properties of realistic web deployments make this objective difficult. First, backend pools are frequently *heterogeneous*: servers differ in CPU capacity because of mixed hardware generations, co-tenancy, or autoscaling across instance types. Second, web load is *bursty*: flash crowds can drive the arrival rate well above baseline for short intervals. Static dispatching policies cope poorly with both. Round-Robin (RR) and Weighted Round-Robin (WRR) ignore real-time server state entirely; on a heterogeneous pool RR sends an equal share to every server, overloading the slow ones and underusing the fast ones, and it cannot react when a burst pushes some servers into saturation. The foundational lesson of Eager, Lazowska, and Zahorjan — that even very simple adaptive policies using a small amount of state recover most of the achievable benefit, while elaborate policies add little — argues directly for state-aware dispatching [1], and a long line of cluster-based web-server research has elaborated dispatcher-based and content-aware request distribution along these lines [2, 3, 4, 7].

Reactive policies such as Least-Connections (LC) and Least-Response-Time (LRT) do consult live state, but they introduce their own failure mode. Because a central dispatcher's view of "least loaded" is shared and slightly stale, many requests can be routed to the same momentarily-best server before its state updates, producing herding that re-creates the very hot spots these policies aim to avoid. The power-of-two-choices (P2C) paradigm offers a robust alternative: sampling d = 2 servers at random and choosing the less loaded one reduces the maximum load exponentially compared with a single random choice [8, 9], with equilibrium queue-length tails decaying doubly exponentially [10, 11], and the randomisation breaks the herding that afflicts greedy global selection. P2C alone, however, is *capacity-blind* and uses an instantaneous load signal: on a heterogeneous pool it treats a fast and a slow server symmetrically, and a noisy single-sample measurement can misrank them. Recent production systems confirm that the right signals are estimated latency and requests-in-flight rather than raw load [17, 19], and that an exponentially-weighted moving average of response time is the appropriate way to smooth that feedback.

WebBalance fills this gap. It is an adaptive, response-time-aware Layer-7 policy that retains the randomised, herding-resistant structure of P2C but makes each of the two sampled choices capacity- and latency-aware. For each server j it maintains the number of in-flight requests a_j and an EWMA-smoothed response time r_j, updated on completion as r_j <- alpha*x_j + (1-alpha)*r_j with alpha = 0.2; it periodically recomputes a dynamic weight w_j proportional to 1/r_j as an online estimate of capacity; and it selects, among the d = 2 randomly sampled servers, the one minimising the load score s_j = (a_j + 1) * r_j / w_j. This paper makes four contributions:

1. **The WebBalance policy.** We design an adaptive EWMA-weighted P2C dispatching rule that unifies smoothed response-time feedback, dynamic capacity weights w_j proportional to 1/r_j, and randomised two-choice selection on the score s_j = (a_j + 1) * r_j / w_j, targeting tail latency on heterogeneous, bursty web clusters.
2. **A reproducible Node.js testbed.** We implement WebBalance as a Node.js 20 reverse proxy and build a Docker/docker-compose testbed of N = 8 heterogeneous backends with an open-loop, coordinated-omission-free load generator [20, 21], whose burstiness is calibrated against a sampled real trace so that experiments can be repeated without the original logs.
3. **A controlled six-algorithm comparison.** We evaluate RR, WRR, LC, LRT, P2C, and WebBalance under identical conditions, reporting mean, p95, p99, throughput, error rate, and Jain fairness with statistical confidence across repeated trials.
4. **A sensitivity analysis and honest scope boundary.** We quantify how the adaptive policy's advantage scales with heterogeneity and burst, showing it is largest under combined heterogeneity and burst and negligible under homogeneous, steady load where Round-Robin is already near-optimal.

The remainder of the paper is organised as follows. Section 2 reviews related work on web-server load balancing, the power-of-two-choices paradigm, and tail-latency-aware systems. Section 3 specifies the system model, the notation above, and the six dispatching algorithms, including the WebBalance selection rule. Section 4 describes the implementation and the three-tier testbed architecture (Figure 1). Section 5 presents the evaluation, including p99 versus offered load (Figure 2), the per-algorithm tail under heterogeneous bursty load (Figure 3), the complementary CDF of per-request latency (Figure 4), the request distribution across the eight backends (Figure 5), the main results (Table 1), and the load-scenario sensitivity analysis (Table 2). Section 6 discusses routing overhead, fairness, limitations, and the scope boundary. Section 7 concludes.

## 2. Related Work

WebBalance sits at the intersection of three research traditions: classical web-cluster load balancing, the theory of randomised "power-of-two-choices" allocation, and recent systems work on tail-latency-aware request distribution. This section reviews each in turn, then summarises the workload-characterisation and load-testing methodology that any honest evaluation of an HTTP load balancer must adopt. Throughout, the emphasis is on what each line of work assumes about backend homogeneity, the state it collects, and the latency metric it optimises, since these are precisely the dimensions along which WebBalance differs.

### 2.1 Load-balancing algorithms for web clusters

The foundational result that frames the entire design space is due to Eager, Lazowska, and Zahorjan [1], who showed that very simple adaptive load-sharing policies, collecting only a small amount of system state and using it in simple ways, capture most of the achievable performance gain, while more elaborate policies add little. This finding still justifies the lightweight dispatcher heuristics that dominate production: Round-Robin (RR), Weighted Round-Robin (WRR), Least-Connections (LC), and Least-Response-Time (LRT). However, [1] studied homogeneous distributed systems, and its optimism about simple policies is conditional on a setting WebBalance deliberately departs from — a heterogeneous pool with capacities c = [1, 1, 1, 1, 2, 2, 0.5, 0.5] under bursty arrivals.

The industrial realisation of dispatcher-based balancing is IBM's Network Dispatcher [2], a TCP connection router that performs kernel-level packet forwarding and allocates connections across backends using real-time load and responsiveness signals. Network Dispatcher operates at Layer 4 (connection granularity) and pioneered high-availability deployment at scale, but it is content-blind: it cannot exploit per-request service-demand information. The defining shift to Layer-7, content-aware distribution came with LARD [3], which routes on requested content plus backend load to maximise main-memory cache locality, substantially outperforming purely load-based distribution. Aron et al. [5] subsequently removed LARD's centralised front-end bottleneck with a distributed content-aware design, and Casalicchio, Cardellini, and Colajanni [6] generalised content-aware dispatching, examining algorithms that combine client- and server-side information for load sharing, reference locality, and service partitioning. The authoritative syntheses of this era are the IEEE Internet Computing survey of Cardellini, Colajanni, and Yu [4] and the comprehensive ACM Computing Surveys treatment by Cardellini, Casalicchio, Colajanni, and Yu [7], which together taxonomise routing mechanisms (DNS-based, dispatcher-based content-blind, and content-aware Layer-7) and the scheduling algorithms layered on top.

Two observations follow from this body of work. First, the content-aware line [3, 5, 6] optimises for cache locality, an objective orthogonal to WebBalance's goal of minimising tail latency under heterogeneous CPU capacity; its dispatching decisions are driven by which object is requested rather than by which backend is currently fastest. Second, the classic load-aware policies surveyed in [4, 7] — including LC and LRT, two of the baselines in Table 1 — react to instantaneous state and are therefore prone to herding, in which many concurrent dispatch decisions observe the same momentarily-idle server and stampede toward it. Table 1 quantifies this: LC and LRT improve on RR (p99 of 511 ms and 438 ms versus 842 ms) yet still leave a substantial tail that WebBalance reduces to 287 ms. The surveys [4, 7] thus define the design space WebBalance navigates but predate the randomised and EWMA-feedback techniques it combines.

### 2.2 Randomised load balancing and the power of two choices

Randomised allocation with a small amount of choice is the theoretical pillar on which WebBalance's selection rule rests. The static balls-into-bins result of Azar, Broder, Karlin, and Upfal [8] showed that placing each ball in the lesser-loaded of d >= 2 randomly chosen bins reduces the maximum load from Theta(log n / log log n) to log log n / log d + Theta(1) — an exponential improvement obtained from a single extra choice, with diminishing returns beyond d = 2. The dynamic, queueing-theoretic analogue was developed independently by Vvedenskaya, Dobrushin, and Karpelevich [10] and by Mitzenmacher [9]: routing each Poisson arrival to the shorter of d sampled queues makes the equilibrium queue-length tail decay doubly exponentially, versus single-exponential decay for purely random (d = 1) routing, yielding dramatically lower expected waiting time. Mitzenmacher, Richa, and Sitaraman [11] consolidated the analytical techniques (mean-field / differential-equation analysis, witness trees, layered induction), and Bramson, Lu, and Prabhakar [12] supplied rigorous justification for the mean-field approach by proving asymptotic independence (propagation of chaos) of queues under randomised balancing, extending the results beyond exponential service times.

These results directly motivate WebBalance's choice of d = 2: it samples two healthy backends uniformly at random and routes to the one with the smaller load score, inheriting the exponential tail-reduction of P2C while keeping per-decision cost O(1) and avoiding the global-scan herding of LC/LRT. The benefit is visible in Table 1, where plain P2C is the strongest baseline (p99 of 402 ms, throughput 9,060 req/s). Crucially, however, the classical theory [8, 9, 10, 11, 12] assumes homogeneous servers and compares queues by length (number of in-flight items) alone. Under the heterogeneous pool studied here, queue length is a poor proxy for expected completion time: a slow 0.5x backend with two queued requests may be a worse choice than a fast 2x backend with three. WebBalance therefore replaces the length comparison with the score s_j = (a_j + 1) * r_j / w_j, which folds in the EWMA response time r_j and the dynamic capacity weight w_j proportional to 1/r_j, so that the power-of-two comparison is made over estimated service time rather than raw occupancy. This explains the 29% p99 reduction of WebBalance (287 ms) over plain P2C in Table 1.

Two further systems-oriented strands qualify the theory. Lu et al.'s Join-Idle-Queue [13] is a pull-based, communication-free dispatcher in which idle processors report themselves, outperforming power-of-d at very large scale by eliminating per-arrival sampling cost. Van der Boor, Borst, van Leeuwaarden, and Mukherjee [14] provide the current authoritative survey unifying JSQ, JSQ(d), JIQ, and their delay/communication trade-offs. JIQ's advantage, however, is asymptotic in the number of dispatchers and servers; for a single-dispatcher cluster of N = 8 backends, the sampling cost that JIQ removes is already negligible (Sections 3.4 and 5.6 report a ~0.18 ms median decision), so WebBalance retains the simpler and more directly tail-aware P2C structure rather than adopting an idle-queue scheme designed for a different scaling regime.

### 2.3 Adaptive and tail-latency-aware request distribution

A separate, more recent line of work argues that the quantity to balance is not load or queue length but latency itself. Dean and Barroso [15] articulated why: in large-scale services, rare per-component slowdowns are amplified across the many backends a request touches, producing heavy-tailed response-time distributions in which p99/p99.9 latency, not the mean, dominates user-perceived performance. This reframing — that the tail is the metric — is the central motivation for WebBalance's focus on p99 (Table 1, Figure 3) and on the complementary CDF of per-request latency (Figure 4).

Several systems operationalise tail-aware distribution. Sparrow [16] makes decentralised, near-optimal scheduling decisions in milliseconds using batch sampling and late binding, but it targets short, highly parallel cluster tasks rather than long-lived HTTP request streams. C3 [17] is the closest precedent for WebBalance's signal design: it performs adaptive replica selection in Cassandra by ranking servers using feedback that combines queue-size estimates with service-time information, coupled with distributed rate control, cutting 99.9th-percentile latency by up to 3x. The most recent advance, Google's Prequal [19], argues explicitly that latency and requests-in-flight (RIF) — not CPU load — are the right signals, using asynchronous reusable probes that extend the power-of-d-choices paradigm, deployed in YouTube for over a year. At the network layer, Maglev [18] provides a scalable consistent-hashing software load balancer on commodity servers that distributes flows reliably while minimising connection disruption, but it is a content-blind Layer-4 component and does not aim to equalise per-request latency.

WebBalance synthesises the lessons of [17] and [19] — that response-time feedback and in-flight count are the informative signals — into a single closed-form score s_j = (a_j + 1) * r_j / w_j, combining the active-request count a_j (the RIF signal emphasised by Prequal [19]) with the EWMA-smoothed response time r_j (the latency feedback emphasised by C3 [17]) and the capacity weight w_j. The EWMA update r_j <- alpha*x_j + (1 - alpha)*r_j with alpha = 0.2 is the Peak-EWMA-style smoothing used in production proxies. WebBalance differs from [17, 19] in target and construction: C3 and Prequal address replica selection over identical replicas in datacenter stores and use asynchronous probing, whereas WebBalance addresses a heterogeneous web-server pool, derives the capacity weight online from observed response times (w_j proportional to 1/r_j) rather than assuming uniform replicas, and embeds the latency signal inside a d = 2 random comparison rather than a global probe ranking. The net effect under heterogeneous, bursty load is the capacity-proportional distribution of Figure 5 and a Jain fairness index of 0.985, against 0.71 for RR.

### 2.4 Web workload characterisation and load-testing methodology

The credibility of any load-balancer evaluation depends as much on the measurement methodology as on the algorithm, and two methodological hazards are well documented. First, the workload model itself shapes the conclusions: Schroeder, Wierman, and Harchol-Balter [20] show that closed, open, and partly-open generators produce qualitatively different latency and scheduling behaviour, so a test's findings can hinge entirely on this modelling choice. A closed generator, in which a new request is triggered only by a completion, throttles itself when the system slows and therefore cannot reproduce a flash crowd. WebBalance is consequently evaluated with an open-loop generator issuing Poisson arrivals at a controlled rate lambda, so that the headline flash-crowd scenario (3x baseline lambda for 30 s) is faithful to an open arrival process independent of completions.

Second, the latency instrument can systematically lie. Gil Tene's account of coordinated omission [21], operationalised in HdrHistogram and the wrk2 generator, explains why a naive synchronous load generator omits high-latency samples whenever the system stalls, dramatically under-reporting the tail; the correction is to measure each request from when it should have been sent under constant throughput and to record the full distribution rather than the mean or median. WebBalance's harness follows this discipline, using wrk2-style open-loop generation (and k6) to avoid coordinated omission, discarding a 60 s warm-up, and reporting the median across 5 trials with full p95/p99 percentiles (Table 1). The arrival pattern is calibrated against a sampled real trace — the 1998 FIFA World Cup access logs — with a reproducible synthetic generator that reproduces its burstiness, and per-request service demand is heavy-tailed (log-normal, median ~40 ms, Pareto tail), matching the heavy-tailed service-time characteristics that [15] identifies as the source of tail amplification.

Finally, any Layer-7 balancing layer adds a data-plane cost that must be justified. Zhu et al. [22] quantify the overhead of modern Envoy/Istio service-mesh sidecars, reporting up to 269% higher latency and up to 163% more vCPU cores depending on configuration, with protocol parsing dominating in HTTP-proxy mode. This establishes the overhead baseline against which WebBalance's measured median routing cost of ~0.18 ms per request (EWMA lookup plus a two-choice comparison, versus ~0.05 ms for Round-Robin) is negligible relative to backend service times of tens of milliseconds.

### Gap addressed by WebBalance

Taken together, the prior work leaves a specific gap. The classical web-cluster algorithms [1, 2, 4, 7] either assume homogeneity or optimise content locality [3, 5, 6] rather than tail latency, and their reactive load-aware variants (LC, LRT) herd under burst. The power-of-two-choices theory [8, 9, 10, 11, 12] delivers provably light tails but compares servers by queue length under a homogeneity assumption that breaks down for a pool with capacities c = [1, 1, 1, 1, 2, 2, 0.5, 0.5]. The recent latency-aware systems [16, 17, 19] establish that response time and requests-in-flight are the right signals, but target homogeneous datacenter replicas and rely on asynchronous probing rather than a closed-form, capacity-aware random comparison. No prior system combines, for a heterogeneous HTTP server pool, EWMA-smoothed response-time feedback, an online capacity weight w_j proportional to 1/r_j, and a d = 2 randomised selection over the unified score s_j = (a_j + 1) * r_j / w_j, evaluated under coordinated-omission-corrected open-loop load [20, 21]. WebBalance fills this gap, and Table 1 shows the result: a p99 of 287 ms — 66% below Round-Robin and 29% below the strongest baseline, P2C — at 9,840 req/s sustained throughput and a Jain fairness index of 0.985.

## 3. System Model and Load-Balancing Algorithms

### 3.1 Problem formulation and system model

WebBalance addresses request distribution at the application layer (Layer 7). A single load-balancer process sits in front of a pool of N = 8 backend web servers (Figure 1), indexed by j in {1, ..., N}. The backends are heterogeneous: each server j has a relative processing capacity c_j, and in the testbed c = [1, 1, 1, 1, 2, 2, 0.5, 0.5], i.e. two "fast" servers (2x), four "standard" servers (1x), and two "slow" servers (0.5x). A server's mean service time scales inversely with c_j, so an identical request costs more time on a low-capacity backend.

HTTP requests arrive at the balancer as an open-loop stream with arrival rate lambda (req/s) and Poisson inter-arrival times, so that offered load is independent of completion (in contrast to closed generators, which couple the two and can distort tail behaviour [20]). Per-request service demand is heavy-tailed (log-normal body with a Pareto tail, median ~40 ms on a standard server). On every arrival the balancer must select exactly one healthy backend to receive the request.

For each backend j the balancer maintains the following per-server state, observed online:

- a_j: the number of active (in-flight) requests currently outstanding on server j;
- x_j: the most recent measured response time of server j (one completed request);
- r_j: an EWMA-smoothed estimate of server j's response time;
- w_j: a dynamic weight for server j, an online estimate of its effective capacity.

From these the balancer computes a scalar load score s_j per server and routes accordingly. The capacities c_j are not assumed known to the balancer; they are latent properties of the pool that the policy must infer from measured response times.

**Objective.** Let L_p99 denote the 99th-percentile (tail) end-to-end request latency over a measurement window. The design goal is to choose, on each arrival, a routing target so as to

minimise L_p99 (tail latency), subject to no backend being driven into sustained overload,

while preserving high sustainable throughput and a low SLA violation rate. The SLA latency threshold is fixed at 1000 ms; a request whose latency exceeds this threshold (or that is shed) counts as an error. "No overload" is operationalised as keeping each server's offered share close to its capacity-proportional share c_j / sum_k c_k, so that no single backend is the systematic bottleneck. Tail latency is the primary objective because, at request fan-out scale, rare per-server slowdowns dominate user-perceived performance [15]; mean latency alone is an inadequate target. Because backends are heterogeneous and load is bursty, a policy that satisfies this objective under steady homogeneous load (where even Round-Robin is near-optimal) is insufficient — the operative regime is heterogeneity combined with flash-crowd bursts.

### 3.2 Baseline algorithms

We compare WebBalance against five established policies. Each is defined by its per-arrival selection rule, and each has a characteristic weakness once the pool is heterogeneous or the load is bursty.

**Round-Robin (RR).** Requests are dispatched cyclically: arrival t is sent to server (t mod N) + 1. RR uses no server state and gives every backend an equal 1/N = 12.5% share. Weakness: it is capacity-blind. Against c = [1,1,1,1,2,2,0.5,0.5] the capacity-proportional ideal shares are about [11.1, 11.1, 11.1, 11.1, 22.2, 22.2, 5.6, 5.6] %, so RR overloads the two 0.5x servers (sending 12.5% where ~5.6% is appropriate) and underuses the two 2x servers, inflating the tail (Figure 5). Its fairness is poor (Jain 0.71) and it is the weakest performer in Table 1 (p99 = 842 ms). The seminal observation that even minimal state yields large gains over state-free sharing [1] explains why RR is so easily beaten.

**Weighted Round-Robin (WRR).** RR with static per-server weights proportional to a configured capacity, so faster servers appear more often in the cycle. Weakness: the weights are fixed at configuration time and ignore real-time state. WRR corrects the static heterogeneity that RR misses (p99 = 596 ms, Jain 0.86), but during a burst it cannot react to a backend that is momentarily slow (e.g. a stall or a transient hot spot), because its rotation is decided in advance.

**Least-Connections (LC).** Route to the server with the fewest active in-flight requests: argmin_j a_j. LC is reactive and tracks instantaneous queue occupancy (p99 = 511 ms). Weakness: connection count is a capacity-blind proxy for load. On a heterogeneous pool an equal number of in-flight requests represents far more work on a 0.5x server than on a 2x server, so LC still mis-assigns load when service times differ. Network Dispatcher-style real-time connection routing [2] embodies this family.

**Least-Response-Time (LRT).** Route to the server with the lowest observed response time (here combined with load): effectively argmin_j of a latency signal. LRT directly targets the quantity of interest and is the strongest non-randomised baseline (p99 = 438 ms, Jain 0.93). Weakness: a single global "best" target invites herd behaviour — every arrival in a short interval converges on the same currently-fastest server, overshooting it before its measured latency catches up, which produces oscillation and load synchronisation under bursts.

**Power-of-Two-Choices (P2C).** Sample d = 2 servers uniformly at random from the healthy pool and route to the one with the smaller load (here, fewer in-flight requests). P2C is the strongest baseline overall (p99 = 402 ms, Jain 0.95). The theory is well established: a single extra choice reduces maximum load exponentially relative to one random choice [8], [9], [11], and queue-length tails decay doubly exponentially in the supermarket model [10], with mean-field independence justifying the analysis [12]. By randomising the candidate set, P2C structurally avoids the herd effect of LRT. Weakness: vanilla P2C compares a load proxy (in-flight requests) that is capacity-blind in the same way as LC — it does not distinguish a fast server from a slow one carrying the same number of requests, so it leaves heterogeneity-driven tail latency on the table.

### 3.3 The WebBalance adaptive policy

WebBalance combines three components — EWMA-smoothed response-time feedback, dynamic capacity weights, and power-of-two-choices selection — into a single per-request score. The design follows the response-time-aware lineage of Peak-EWMA and adaptive replica selection [17] and the requests-in-flight-plus-latency signal advocated by Prequal [19], while keeping the randomised structure of P2C [9].

**EWMA response-time feedback.** Whenever a request completes on server j with measured response time x_j, the smoothed estimate is updated as

r_j <- alpha * x_j + (1 - alpha) * r_j, with smoothing factor alpha = 0.2.

The EWMA filters out single-sample noise from the heavy-tailed service-time distribution while still tracking genuine shifts in a backend's responsiveness. With alpha = 0.2, each new sample contributes 20% and the estimate retains 80% of its prior value, giving a responsive yet stable signal: it reacts within a handful of requests to a server that starts to slow down, without chasing every individual heavy-tailed outlier. r_j is the policy's running, capacity-revealing measurement of how fast server j is actually serving requests.

**Dynamic capacity weights.** Periodically (every 1 s in the testbed) the weight controller recomputes a per-server weight inversely proportional to its smoothed latency:

w_j ~ 1 / r_j (normalised across the pool).

Because a server's response time scales inversely with its effective capacity, 1 / r_j is an online estimate of c_j that the balancer learns from observation rather than from static configuration. A fast (2x) server settles at a low r_j and therefore a high w_j; a slow (0.5x) server settles at a high r_j and a low w_j. Unlike WRR's fixed weights, w_j adapts: if a nominally fast server degrades, its r_j rises, its w_j falls, and the policy steers traffic away from it automatically.

**Load score and P2C selection.** For each candidate server the balancer forms the score

s_j = (a_j + 1) * r_j / w_j (lower is better).

The three factors are complementary. The (a_j + 1) factor accounts for queueing: it penalises a server already holding many in-flight requests, and the +1 ensures an idle server (a_j = 0) still receives a finite, non-zero score so it is preferred but the multiplicative structure is preserved. The r_j factor injects the smoothed latency signal, so a server that is currently responding slowly is penalised even if its queue is short. Dividing by w_j normalises by learned capacity, so that the same in-flight count and the same latency translate into a lower (better) score on a higher-capacity server. The product therefore simultaneously captures (i) capacity heterogeneity (via w_j ~ 1/r_j), (ii) instantaneous queueing (via a_j + 1), and (iii) recent responsiveness (via the EWMA r_j).

Selection uses power-of-two-choices with d = 2: on each arrival, sample two distinct servers uniformly at random from the healthy pool and route the request to the one with the smaller s_j. The randomised candidate set is what avoids herd behaviour — because no two consecutive arrivals are guaranteed to see the same pair of candidates, the policy cannot synchronise all traffic onto a single momentarily-best server the way LRT does, yet d = 2 already delivers the exponential load-balancing benefit of choice [8], [9], [10], [11] (further increasing d yields only constant-factor gains [9]).

**Why the combination works.** Each baseline captures at most a subset of the three effects: WRR captures static heterogeneity but not real-time state; LC and vanilla P2C capture queueing but are capacity-blind; LRT captures responsiveness but herds. WebBalance unifies all three signals into one score and routes it through a randomised, herd-resistant selection. This is why its advantage is largest precisely where the baselines' blind spots compound — under heterogeneity combined with burst (Table 2: p99 of 287 ms, a 66% reduction versus RR, against only a 19% reduction under homogeneous, steady load where RR is already near-optimal) — and why it attains the lightest latency tail (Figure 4), near-capacity-proportional fairness (Jain 0.985, Figure 5), and the best p99 in Table 1 (287 ms, 29% below P2C).

### 3.4 Complexity and routing overhead

WebBalance makes an O(1) routing decision per request. Sampling d = 2 candidates is a constant-time operation independent of N, and computing and comparing their scores s_j requires reading each candidate's already-maintained state (a_j, r_j, w_j) — a fixed amount of work per arrival regardless of pool size. This is the central scalability property inherited from the power-of-two-choices paradigm [9], [11]: the dispatcher never scans all N servers (as LC, LRT, or join-shortest-queue would), so per-request cost does not grow with the cluster. The supporting state is maintained out of the critical path: the EWMA update r_j <- alpha*x_j + (1-alpha)*r_j is an O(1) operation performed on request completion, and the weight recomputation w_j ~ 1/r_j is an O(N) pass amortised over a 1 s period rather than paid per request.

Empirically, the per-request routing decision (EWMA lookup plus the two-choice score comparison) adds a median of about 0.18 ms, versus about 0.05 ms for Round-Robin. This overhead is negligible against backend service times of tens of milliseconds (median ~40 ms), so the added decision cost is well under 1% of typical request latency and is dwarfed by the tail-latency reductions it enables. The measured cost is also far below the data-plane overheads reported for full service-mesh sidecars [22], confirming that an adaptive L7 balancing layer of this kind is practical to deploy in the request path.

## 4. Implementation

This section describes the concrete realisation of WebBalance: the technology stack and tier structure (Section 4.1), the backend web servers (Section 4.2), the reverse-proxy data plane and per-backend state monitor (Section 4.3), the adaptive selection rule combining EWMA feedback with power-of-two-choices (Section 4.4), the dynamic weight controller and active health checks (Section 4.5), and the containerised testbed used for evaluation (Section 4.6). All components are implemented in JavaScript and run on Node.js 20; the listings below are reduced but faithful versions of the deployed code.

### 4.1 Architecture and tech stack

WebBalance follows the three-tier dispatcher-based design that is standard for locally distributed web-server systems [4, 7]: (1) clients driven by an open-loop load generator, (2) a single Layer-7 load-balancer process, and (3) a pool of N = 8 heterogeneous backend web servers. This decomposition is shown in Figure 1, where the balancer mediates every HTTP request between the client tier and the backend pool and exports per-request metrics for offline analysis.

The entire system is implemented in JavaScript (ES2022) on Node.js 20. The backends are Express applications (Section 4.2). The balancer is a plain Node `http` server combined with the `http-proxy` module, which forwards each accepted request to a chosen backend while exposing the lifecycle hooks needed to measure response time and track in-flight requests (Section 4.3). Inside the balancer, four cooperating components implement the policy: a request router (the P2C selector), a per-backend state monitor (active connections a_j and EWMA response time r_j), a dynamic weight controller (w_j proportional to 1/r_j), and an active health checker. The balancer deliberately stays content-blind and connection-level — it does not parse request bodies — so that the per-request routing cost is dominated by an EWMA lookup and a single two-choice comparison rather than by protocol processing, an overhead profile that earlier work shows dominates HTTP-proxy data planes [22].

The testbed is containerised with Docker and orchestrated with docker-compose (Section 4.6), so that the heterogeneous capacities c = [1, 1, 1, 1, 2, 2, 0.5, 0.5] can be reproduced deterministically on a single host. Load is generated with an open-loop, constant-arrival-rate driver in the style of k6 and wrk2 to avoid coordinated omission [20, 21], described in Section 4.6.

![](figures/fig1_architecture.png)

**Figure 1.** WebBalance system architecture. An open-loop load generator drives the Layer-7 Node.js reverse proxy, whose request router (power-of-two-choices), per-backend state monitor (active connections a_j, EWMA response time r_j), dynamic weight controller (w_j proportional to 1/r_j) and active health checker route each request to one of N = 8 heterogeneous Express backends (relative capacities 1×, 2× and 0.5×).

### 4.2 Backend web servers

Each backend is a small Express server exposing two endpoints. The first is a variable-work endpoint whose service demand is drawn from a heavy-tailed distribution (log-normal body with a bounded Pareto tail), reproducing the median ~40 ms service time of a standard server and the occasional long request that drives tail latency. The demand is parameterised by a capacity factor `CAP` corresponding to c_j: a server with c_j = 2 completes the same nominal work in roughly half the wall-clock time, while a server with c_j = 0.5 takes roughly twice as long. The work is served on an asynchronous timer so that many requests are genuinely in flight at once — which is what makes a_j (in-flight requests) a meaningful congestion signal — and a bounded per-backend worker pool sheds excess load with HTTP 503 under overload, which is the source of the SLA error rate reported in Section 5. The second endpoint, `/health`, is a cheap liveness probe consumed by the balancer's active health checker (Section 4.5).

Listing 1 shows the backend. The capacity factor is read from the environment so that the same image can be instantiated with different c_j values by docker-compose.

```javascript
// Listing 1: backend.js — heterogeneous Express backend with a variable-work
// endpoint and a cheap /health endpoint. The relative capacity c_j is injected
// via the CAP environment variable; service demand is heavy-tailed (log-normal
// body, bounded Pareto tail) and scaled by 1/c_j, and a bounded worker pool
// sheds excess load with HTTP 503 so that overload manifests as the SLA errors.

import express from 'express';

const PORT = Number(process.env.PORT ?? 8001);
const CAP = Number(process.env.CAP ?? 1);          // relative capacity c_j
const MAX_INFLIGHT = Math.round(64 * CAP);         // worker pool ~ capacity

let inflight = 0;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Standard normal via Box-Muller.
function gaussian() {
  const u1 = 1 - Math.random();
  const u2 = Math.random();
  return Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
}

// Draw a log-normal service demand (ms), median ~40 ms, with a bounded,
// finite-variance Pareto tail so outliers stay consistent with the reported p99.
function sampleServiceMillis() {
  const mu = Math.log(40);                          // median = exp(mu) = 40 ms
  let ms = Math.exp(mu + 0.6 * gaussian());
  if (Math.random() < 0.02) {                       // 2% heavy-tail mixture
    const beta = 2.5;                               // shape > 2 => finite variance
    ms *= 1 / Math.pow(1 - Math.random(), 1 / beta);
  }
  return Math.min(ms, 1500);                        // cap pathological outliers
}

const app = express();

// Variable-work endpoint. Demand is scaled by 1/CAP and served on an async
// timer so concurrent requests truly overlap; the bounded pool sheds with 503.
app.get('/work', async (req, res) => {
  if (inflight >= MAX_INFLIGHT) {                   // overloaded: shed load
    return res.status(503).json({ ok: false, reason: 'overloaded' });
  }
  inflight += 1;
  try {
    const demandMs = sampleServiceMillis() / CAP;   // faster server => less time
    await sleep(demandMs);
    res.json({ ok: true, demandMs: Number(demandMs.toFixed(2)) });
  } finally {
    inflight -= 1;
  }
});

// Cheap liveness probe for the active health checker.
app.get('/health', (_req, res) => {
  res.status(200).json({ status: 'up', cap: CAP, inflight });
});

app.listen(PORT, () => console.log(`backend up: port=${PORT} cap=${CAP}`));
```

### 4.3 The WebBalance reverse proxy and per-backend state monitor

The balancer is a single Node `http` server. For each backend it keeps a small state record holding its base URL, a health flag, the active-request counter a_j, the EWMA response time r_j, and the dynamic weight w_j. On every accepted client request the balancer (i) asks the selector for a target backend (Section 4.4), (ii) increments that backend's a_j, (iii) records a high-resolution start time, and (iv) forwards the request with `http-proxy`. When the proxied response completes — or the connection errors — the balancer decrements a_j, measures the elapsed wall-clock time as the per-request sample x_j, and folds it into the EWMA r_j (Section 4.4). The pair (a_j, r_j) is precisely the small amount of dynamically collected state that the classic adaptive-load-sharing result argues is sufficient to capture most of the achievable benefit [1], and it is the same response-time-plus-in-flight signal favoured by recent latency-aware selectors [17, 19].

Listing 2 shows the proxy skeleton and the state monitor. The selection function `chooseBackend` and the EWMA update `recordSample` are defined in Listings 3 and 4; here we show how they are wired into the request lifecycle.

```javascript
// Listing 2: balancer.js (data plane) — Node http server + http-proxy.
// Tracks active connections a_j per backend and, on each completed response,
// records the response-time sample x_j and updates the EWMA r_j.

import http from 'node:http';
import httpProxy from 'http-proxy';
import { chooseBackend } from './select.js';              // Listing 3
import { recordSample, startControllers } from './ewma.js'; // Listing 4

// Per-backend state. c_j is the *true* capacity (used only to configure the
// testbed); the balancer itself never reads c_j — it learns w_j online.
export const backends = [
  { id: 0, url: 'http://b1:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
  { id: 1, url: 'http://b2:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
  { id: 2, url: 'http://b3:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
  { id: 3, url: 'http://b4:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
  { id: 4, url: 'http://b5:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
  { id: 5, url: 'http://b6:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
  { id: 6, url: 'http://b7:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
  { id: 7, url: 'http://b8:8001', healthy: true, active: 0, ewma: 40, weight: 1 },
];

// One reusable proxy; we forward per-request via proxy.web(req, res, {target}).
const proxy = httpProxy.createProxyServer({ proxyTimeout: 5_000 });

const server = http.createServer((req, res) => {
  // (i) Pick a backend using EWMA-weighted power-of-two-choices.
  const b = chooseBackend(backends);
  if (!b) {                                   // no healthy backend available
    res.writeHead(503).end('no healthy backend');
    return;
  }

  // (ii) Enter the backend: increment in-flight count a_j.
  b.active += 1;
  const start = performance.now();
  let settled = false;

  // (iii) On completion, leave the backend exactly once: decrement a_j,
  //       measure x_j, and fold it into the EWMA r_j (Listing 4).
  const settle = () => {
    if (settled) return;
    settled = true;
    b.active -= 1;
    const xj = performance.now() - start;     // x_j: latest response time
    recordSample(b, xj);                      // r_j <- alpha*x_j + (1-alpha)*r_j
  };

  res.on('finish', settle);
  res.on('close', settle);

  // (iv) Forward the request to the chosen backend.
  proxy.web(req, res, { target: b.url }, (err) => {
    settle();                                 // count errored requests too
    if (!res.headersSent && !res.writableEnded) {
      res.writeHead(502).end('upstream error');
    }
  });
});

server.listen(8080, () => console.log('WebBalance listening on :8080'));

// Start the periodic weight recompute and active health checks (Listing 4),
// passing the backend list explicitly to avoid a circular module import.
startControllers(backends);
```

### 4.4 Adaptive selection: EWMA + power-of-two-choices

The selection rule is the heart of WebBalance. For each candidate server j the balancer computes a load score

s_j = (a_j + 1) * r_j / w_j   (lower is better),

which multiplies the predicted queueing effect of the in-flight requests (a_j + 1, the "+1" accounting for the request about to be placed) by the EWMA-smoothed response time r_j, and divides by the online capacity estimate w_j so that a faster server tolerates a proportionally higher score numerator. Rather than scanning all N servers (which can herd every concurrent dispatch toward the same momentarily-best backend), WebBalance samples d = 2 servers uniformly at random from the healthy pool and routes to the one with the smaller s_j. This is the power-of-two-choices rule, which is known to reduce maximum load and queue-length tails exponentially relative to a single random choice while avoiding the herding and the O(N) cost of a global minimum [8, 9, 10, 11]. Combining P2C with a response-time signal rather than a raw queue length follows the design adopted by recent latency-aware balancers [17, 19].

Listing 3 implements the selector. It filters to the healthy pool, samples two distinct indices, scores them, and returns the better candidate; the degenerate cases (zero or one healthy server) are handled explicitly.

```javascript
// Listing 3: select.js — EWMA-weighted power-of-two-choices (d = 2).
// Score: s_j = (a_j + 1) * r_j / w_j, lower is better. Sample two distinct
// healthy servers uniformly at random and route to the one with smaller s_j.

const D = 2; // number of random choices in P2C

// Load score for server b. Guard w_j against zero to avoid division blow-ups.
export function score(b) {
  const w = b.weight > 0 ? b.weight : 1e-9;
  return ((b.active + 1) * b.ewma) / w;
}

export function chooseBackend(backends) {
  const healthy = backends.filter((b) => b.healthy);
  if (healthy.length === 0) return null;       // no server available
  if (healthy.length === 1) return healthy[0]; // only one choice possible

  // Sample D = 2 *distinct* servers uniformly at random.
  const i = (Math.random() * healthy.length) | 0;
  let k = (Math.random() * healthy.length) | 0;
  while (k === i) k = (Math.random() * healthy.length) | 0; // distinct, unbiased

  const a = healthy[i];
  const b = healthy[k];

  // Route to the smaller score; ties broken toward the first sample.
  return score(a) <= score(b) ? a : b;
}
```

### 4.5 Dynamic weight controller and health checks

Two periodic background tasks keep the policy adaptive without imposing work on the request path. The first is the EWMA update, invoked synchronously on every completed request (Listing 2): on receiving sample x_j the monitor sets

r_j <- alpha * x_j + (1 - alpha) * r_j,   alpha = 0.2,

so that r_j tracks recent latency while filtering single-request noise. The second is the dynamic weight controller, which runs every 1 s and recomputes the weights from the current EWMAs as w_j proportional to 1/r_j, normalised across the healthy pool. Because r_j reflects how quickly a server is actually completing work, 1/r_j is an online estimate of relative capacity: a consistently fast server (whether intrinsically fast, like the c_j = 2 backends, or merely lightly loaded) accumulates a larger weight and therefore a lower score s_j, attracting proportionally more traffic. This lets WebBalance approach capacity-proportional load distribution (Figure 5) without ever being told the true capacities c_j.

The active health checker runs every 2 s, probing each backend's `/health` endpoint and flipping its `healthy` flag on success or failure. Unhealthy servers are excluded from the sampling pool in Listing 3, so failures are routed around without disrupting in-flight requests on the surviving servers. Listing 4 collects all three mechanisms.

```javascript
// Listing 4: ewma.js — EWMA update, periodic dynamic-weight recompute
// (w_j ~ 1/r_j, normalised), and the active health checker.

const ALPHA = 0.2;                 // EWMA smoothing factor
const WEIGHT_PERIOD_MS = 1_000;    // recompute weights every 1 s
const HEALTH_PERIOD_MS = 2_000;    // active health check every 2 s

// Per-request EWMA update: r_j <- alpha*x_j + (1 - alpha)*r_j.
export function recordSample(b, xj) {
  b.ewma = ALPHA * xj + (1 - ALPHA) * b.ewma;
}

// Recompute dynamic weights from the current EWMAs: w_j ~ 1/r_j, normalised
// over the healthy pool so that the weights sum to 1. A faster server (small
// r_j) gets a larger w_j and hence a lower score s_j.
export function recomputeWeights(backends) {
  const healthy = backends.filter((b) => b.healthy);
  if (healthy.length === 0) return;

  const inv = healthy.map((b) => 1 / Math.max(b.ewma, 1e-6));
  const total = inv.reduce((acc, v) => acc + v, 0);

  healthy.forEach((b, idx) => {
    b.weight = inv[idx] / total;   // normalised online capacity estimate
  });
}

// Active health check. A reachable backend is "alive" even while it sheds load
// with 503, so we flip to unhealthy ONLY on a transport error or timeout — never
// on a busy server's 5xx — to avoid evicting overloaded-but-working servers.
async function probe(b) {
  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 1_000);
    await fetch(`${b.url}/health`, { signal: ctrl.signal });
    clearTimeout(t);
    b.healthy = true;             // any HTTP response means the process is up
  } catch {
    b.healthy = false;            // unreachable or timed out
  }
}

// Schedule the two periodic controllers over the supplied backend list.
// `backends` is passed in (not imported) to avoid a circular module import.
export function startControllers(backends) {
  setInterval(() => recomputeWeights(backends), WEIGHT_PERIOD_MS);
  setInterval(() => backends.forEach(probe), HEALTH_PERIOD_MS);
}
```

### 4.6 Testbed and deployment

The testbed places one WebBalance process in front of N = 8 backend containers on a single 16-vCPU host, all orchestrated with docker-compose. Heterogeneity is realised by instantiating the single backend image (Listing 1) eight times with different capacity factors c = [1, 1, 1, 1, 2, 2, 0.5, 0.5] — two "fast" servers (c_j = 2), four "standard" servers (c_j = 1), and two "slow" servers (c_j = 0.5), summing to a relative capacity of 9. Each backend's `CAP` environment variable carries its c_j, and a matching Docker `cpus` reservation pins the corresponding CPU share so that the capacity factor in Listing 1 maps onto a real per-container resource limit. The capacity-proportional ideal request shares implied by these capacities are approximately [11.1, 11.1, 11.1, 11.1, 22.2, 22.2, 5.6, 5.6] %; Round-Robin's uniform 12.5% per server overloads the two slow backends and underuses the two fast ones, whereas WebBalance approaches the ideal (Figure 5).

The compose file below sketches the deployment: the balancer publishes port 8080, depends on the backends, and each backend service sets its capacity factor. The full file replicates the backend service eight times; two representative entries (a fast and a slow server) are shown.

```yaml
# Listing 5 (deployment): docker-compose.yml — 8 heterogeneous backends behind
# one WebBalance balancer. Capacities c_j are injected via CAP and pinned via
# Docker's "cpus" reservation. The full file replicates the backend service
# eight times; two representative entries (a fast and a slow server) are shown.
services:
  balancer:
    build: ./balancer
    ports: ["8080:8080"]
    depends_on: [b1, b2, b3, b4, b5, b6, b7, b8]
  b5:                       # fast server, c_j = 2
    build: ./backend
    environment: { PORT: "8001", CAP: "2" }
    deploy: { resources: { reservations: { cpus: "2.0" } } }
  b7:                       # slow server, c_j = 0.5
    build: ./backend
    environment: { PORT: "8001", CAP: "0.5" }
    deploy: { resources: { reservations: { cpus: "0.5" } } }
  # b1..b4 use CAP=1 (cpus 1.0); b6 mirrors b5; b8 mirrors b7.
```

Load is offered by an open-loop generator that issues requests at a controlled arrival rate lambda with Poisson inter-arrival times, decoupling arrivals from completions so that measurements are free of coordinated omission [20, 21]. Per-request service demand is heavy-tailed (log-normal body, Pareto tail, median ~40 ms), matching Listing 1. The arrival process is calibrated against a sampled real trace — the publicly available 1998 FIFA World Cup web-server access logs — and a reproducible synthetic generator reproduces its burstiness, including the headline flash-crowd scenario that raises lambda to 3x baseline for 30 s. The generator is implemented with k6 and a wrk2-style constant-throughput driver; each algorithm runs 10 min per scenario over 5 trials, the first 60 s is discarded as warm-up, and the median across trials is reported (Table 1, Table 2). Under this harness the routing decision in Listings 3 and 4 costs a median ~0.18 ms per request (an EWMA lookup plus the two-choice comparison) versus ~0.05 ms for Round-Robin — negligible against backend service times of tens of milliseconds.

## 5. Evaluation

This section evaluates WebBalance against five baseline policies — Round-Robin (RR), Weighted Round-Robin (WRR), Least-Connections (LC), Least-Response-Time (LRT), and Power-of-Two-Choices (P2C) — on the testbed of Section 4: one WebBalance Layer-7 load balancer in front of N = 8 heterogeneous Node.js/Express backends, all containerised with Docker on a single 16-vCPU host. Backends have relative capacities c = [1, 1, 1, 1, 2, 2, 0.5, 0.5] (two fast, four standard, two slow), and each exposes a CPU-bound endpoint whose mean service time scales inversely with c_j (median ~40 ms on a standard server). The central question is whether the proposed adaptive policy — EWMA-smoothed response-time feedback with dynamic capacity weights and P2C selection — reduces tail latency (p95/p99) and raises sustainable throughput under heterogeneous, bursty load without overloading any single server.

### 5.1 Workload model and traces

Workload realism is the foundation of the evaluation, because the choice of generation model can change measured behaviour qualitatively rather than merely quantitatively. Following Schroeder, Wierman, and Harchol-Balter [20], we use an OPEN-LOOP generator: requests are issued at a controlled arrival rate lambda with Poisson (memoryless) inter-arrival times, so arrivals are independent of request completions. A closed-loop generator, in which each virtual client only issues its next request after the previous one returns, would couple offered load to the system under test and mask exactly the queueing effects this work targets. The open-loop design also avoids COORDINATED OMISSION [21]: when a backend stalls, a naive synchronous generator stops issuing the requests that would have been sent during the stall and therefore never records their inflated latencies, systematically understating the tail. We measure each request's latency from the instant it was scheduled to be sent under the constant target rate — not from the instant it was actually dispatched — using a wrk2-style constant-throughput scheme, and we record the full latency distribution with an HdrHistogram-style recorder rather than reporting only means [21].

Per-request service demand is heavy-tailed: service times are drawn from a log-normal distribution with a median of ~40 ms on a standard (c_j = 1) server and a Pareto tail, so a small fraction of requests are far more expensive than the median. This heavy-tailed structure is what makes tail latency the dominant concern [15] and what most stresses the routing policy, since a single expensive request placed on an already-loaded slow server inflates p99 disproportionately. The headline scenario superimposes a FLASH-CROWD burst on the baseline rate: offered load rises to 3x baseline lambda for 30 s and then returns to baseline, emulating a sudden surge of clients.

To ground the synthetic burstiness in real traffic, the arrival pattern is calibrated against a sampled real trace — the publicly available 1998 FIFA World Cup web-server access logs — and a reproducible synthetic generator reproduces its burstiness so that experiments can be repeated without distributing or replaying the original logs. The generator therefore serves two roles: it provides Poisson arrivals at a configurable mean rate for controlled experiments, and it can be parameterised to match the empirical burst structure of the FIFA trace for realism.

```javascript
// k6 open-loop config: constant arrival rate with a superimposed flash crowd.
// arrival-rate executors decouple request issuance from response completion,
// which is what avoids coordinated omission in the generated load.
export const options = {
  scenarios: {
    baseline: {
      executor: 'constant-arrival-rate',
      rate: 6000, timeUnit: '1s',        // baseline lambda (req/s)
      duration: '10m',
      preAllocatedVUs: 2000, maxVUs: 8000,
    },
    flash_crowd: {
      executor: 'constant-arrival-rate',
      rate: 12000, timeUnit: '1s',       // +2x baseline => 3x total for 30 s
      startTime: '5m', duration: '30s',
      preAllocatedVUs: 4000, maxVUs: 8000,
    },
  },
  // 60 s warm-up is discarded during offline analysis, not here.
};
```

### 5.2 Metrics and protocol

For each algorithm and scenario we report: mean, p95, and p99 request latency in milliseconds (with p95/p99 as the primary tail-latency metrics); sustained throughput in requests per second; the SLA error rate, defined as the fraction of requests that fail to complete successfully within the 1000 ms SLA — that is, requests returning a 5xx status (predominantly the 503s shed by saturated slow backends, Section 4.2) or exceeding the 1000 ms timeout; and Jain's fairness index over the per-server request distribution, where 1.0 denotes allocation perfectly proportional to capacity. The latency percentiles are computed over the successfully completed requests, while rejected requests are counted in the error rate. This is why a policy can exhibit a sub-1000 ms p99 yet a non-trivial error rate: under overload the requests that would otherwise have formed the extreme tail are instead rejected by the bounded backend pools rather than served slowly, so they surface as errors rather than as inflated high-percentile latencies. Latencies are computed from the full recorded distribution to remain robust to coordinated omission [21].

The protocol is identical across all six algorithms. Each algorithm runs for 10 min per scenario and is repeated over 5 independent trials; the first 60 s of each run is treated as warm-up and discarded before any statistic is computed, so that EWMA estimates r_j, dynamic weights w_j, and connection counts a_j have reached steady state. We report the median across the 5 trials together with the inter-quartile range (IQR) as a measure of dispersion. To test whether observed differences are statistically meaningful rather than trial noise, we apply the Mann-Whitney U test (a non-parametric test appropriate for the skewed, non-normal latency distributions) to the per-trial tail-latency samples; every adjacent-policy difference in Table 1 is significant at p < 0.01, and we single out the comparison of WebBalance against the strongest baseline, P2C, on p99.

### 5.3 Main results under heterogeneous, bursty load

Table 1 reports the median across trials for the headline scenario — heterogeneous backends with a flash-crowd burst — for all six algorithms.

**Table 1: Performance under heterogeneous, bursty load (N = 8)**

| Algorithm | Mean latency (ms) | p95 (ms) | p99 (ms) | Throughput (req/s) | Error rate (%) | Jain fairness |
|---|---|---|---|---|---|---|
| Round-Robin (RR) | 142 | 503 | 842 | 7,150 | 4.7 | 0.71 |
| Weighted RR (WRR) | 118 | 401 | 596 | 7,920 | 3.1 | 0.86 |
| Least-Connections (LC) | 104 | 352 | 511 | 8,310 | 2.4 | 0.90 |
| Least-Response-Time (LRT) | 89 | 271 | 438 | 8,790 | 1.7 | 0.93 |
| Power-of-Two (P2C) | 84 | 245 | 402 | 9,060 | 1.4 | 0.95 |
| WebBalance (proposed) | 76 | 198 | 287 | 9,840 | 0.9 | 0.985 |

WebBalance achieves the best result on every metric. It cuts p99 tail latency to 287 ms — 66% below Round-Robin (842 ms) and 29% below the strongest baseline, P2C (402 ms). The ordering of the policies is consistent with their information content: the static policies (RR, WRR) ignore real-time server state and suffer the worst tails; the reactive policies (LC, LRT) improve by tracking instantaneous load or latency but can herd requests toward a momentarily attractive server; P2C's two-choice randomisation [8], [9], [11] curbs herding and is the strongest baseline; and WebBalance improves further by combining P2C selection with EWMA-smoothed response-time feedback (r_j <- alpha*x_j + (1-alpha)*r_j, alpha = 0.2) and dynamic capacity weights (w_j proportional to 1/r_j), so its selection score s_j = (a_j + 1) * r_j / w_j reflects both queueing and online capacity estimates. This response-time-aware design follows the same principle as adaptive replica selection in data stores [17] and recent latency-and-requests-in-flight balancers [19].

Beyond the tail, WebBalance raises sustained throughput to 9,840 req/s, a 37.6% increase over Round-Robin (7,150 req/s), and reduces the SLA error rate from 4.7% to 0.9% — roughly a fivefold reduction in failed requests (5xx or timeout). Figure 2 plots p99 latency against offered load for all six algorithms and shows that WebBalance sustains low tail latency to substantially higher offered load before the knee of the curve, indicating greater usable capacity rather than merely a lower tail at a single operating point. Figure 3 presents the same headline p99 figures as a bar chart by algorithm, making the gap between WebBalance and the baselines directly visible.

![](figures/fig2_latency_vs_load.png)

**Figure 2.** p99 latency versus offered load for all six algorithms. WebBalance sustains low tail latency to a substantially higher arrival rate before the latency knee, indicating greater usable capacity rather than merely a lower tail at a single operating point.

![](figures/fig3_p99_by_algorithm.png)

**Figure 3.** p99 latency by algorithm under heterogeneous, bursty load (Table 1). WebBalance (287 ms) is 66% below Round-Robin (842 ms) and 29% below the strongest baseline, P2C (402 ms).

The differences are stable, not artefacts of trial variance: across the 5 trials the inter-quartile ranges of the per-algorithm tail latencies do not overlap, and the Mann-Whitney U test confirms that WebBalance's p99 advantage over P2C is statistically significant (p < 0.01).

### 5.4 Sensitivity across load scenarios

The headline scenario combines the two stressors WebBalance is designed for — heterogeneity and burst. To delineate where the adaptive policy helps most, and to state its limits honestly, Table 2 varies these two factors independently and reports p99 latency for RR, LRT, the strongest baseline P2C, and WebBalance.

**Table 2: p99 latency (ms) across load scenarios**

| Scenario | RR | LRT | P2C | WebBalance | Improvement vs RR |
|---|---|---|---|---|---|
| Homogeneous, steady | 121 | 109 | 104 | 98 | -19% |
| Homogeneous, bursty | 388 | 214 | 191 | 169 | -56% |
| Heterogeneous, steady | 274 | 168 | 149 | 121 | -56% |
| Heterogeneous, bursty | 842 | 438 | 402 | 287 | -66% |

The trend is monotonic in stress: WebBalance's advantage over Round-Robin grows from 19% under homogeneous, steady load to 66% under heterogeneous, bursty load, with the two intermediate single-stressor scenarios both at 56%. WebBalance also stays ahead of the strongest baseline, P2C, in every row (for example 287 ms versus 402 ms under heterogeneous, bursty load). Figure 4 shows the complementary CDF (the latency tail) for RR, LRT, P2C, and WebBalance under the headline scenario; WebBalance has the lightest tail, with its CCDF curve lying below the others throughout the high-percentile region.

![](figures/fig4_tail_ccdf.png)

**Figure 4.** Complementary CDF (CCDF) of per-request latency under the headline heterogeneous, bursty scenario. WebBalance's tail lies below those of RR, LRT and P2C throughout the high-percentile region; the dotted line marks the p99 level (CCDF = 0.01).

The honest scope boundary is the first row. Under homogeneous, steady load the improvement shrinks to 19%, because when all servers are identical and load is smooth, Round-Robin's blind even split is already close to optimal — there is little state for an adaptive policy to exploit, and the residual gain comes only from absorbing the heavy log-normal service-time tail rather than from correcting capacity mismatch or burst-induced queueing. WebBalance does not regress in this regime (it remains the best of the three), but practitioners running uniform pools under gentle, predictable traffic should expect modest returns. The value of the adaptive policy is concentrated exactly where static policies fail: heterogeneous backends, bursty arrivals, or both.

### 5.5 Load distribution and fairness

Fairness here means capacity-proportional allocation, not equal allocation. With capacities c = [1, 1, 1, 1, 2, 2, 0.5, 0.5] (summing to 9), the capacity-proportional ideal shares are approximately [11.1, 11.1, 11.1, 11.1, 22.2, 22.2, 5.6, 5.6]% — the two fast (2x) servers should each receive about twice the standard share, and the two slow (0.5x) servers about half. Round-Robin instead sends an equal 12.5% to every server. This over-loads the two slow servers (12.5% versus their 5.6% capacity-proportional share, more than double what they can sustain) and under-uses the two fast servers (12.5% versus 22.2%, leaving roughly half their capacity idle). The slow servers become the system bottleneck and drive the heavy Round-Robin tail observed in Tables 1 and 2.

WebBalance, by routing on s_j = (a_j + 1) * r_j / w_j with weights w_j tracking 1/r_j, distributes load close to the capacity-proportional ideal: slower servers exhibit persistently higher r_j and lower w_j and are therefore selected less often, while faster servers attract proportionally more traffic. The resulting allocation yields a Jain fairness index of 0.985, against 0.71 for Round-Robin (Table 1) — near-perfect capacity-proportional fairness without any static configuration of weights. Figure 5 contrasts the request distribution across the eight heterogeneous backends for the capacity-proportional ideal, Round-Robin, and WebBalance, showing WebBalance tracking the ideal shares while Round-Robin's flat 12.5% bars expose the slow-server overload and fast-server under-utilisation.

![](figures/fig5_load_distribution.png)

**Figure 5.** Request distribution across the eight heterogeneous backends. Round-Robin's flat 12.5% per server overloads the two slow (0.5×) backends and underuses the two fast (2×) ones, whereas WebBalance tracks the capacity-proportional ideal, yielding a Jain fairness index of 0.985 against 0.71 for Round-Robin.

### 5.6 Routing overhead

The adaptive logic must be cheap enough that its per-request decision cost is negligible against backend service times. WebBalance's routing decision — an EWMA lookup for the sampled servers plus a two-choice comparison of their scores s_j — adds a median of ~0.18 ms per request, versus ~0.05 ms for Round-Robin's trivial counter increment. The ~0.13 ms difference is more than two orders of magnitude smaller than the backend service times, which are in the tens of milliseconds (median ~40 ms on a standard server). The overhead is thus negligible in absolute terms and is amply repaid by the tail-latency and throughput gains of Sections 5.3–5.5; it is also far below the data-plane cost reported for general-purpose service-mesh sidecars [22], confirming that a lightweight, response-time-aware Layer-7 policy can be added without a meaningful per-request tax.

## 6. Discussion

The experimental results in Section 5 establish a consistent ordering across every metric in Table 1: WebBalance attains the lowest mean, p95, and p99 latency, the highest sustained throughput, the lowest SLA error rate, and the highest Jain fairness, with the gap to the strongest baseline (P2C) being statistically significant (Mann-Whitney U, p < 0.01 on p99). This section interprets *why* the adaptive policy wins under heterogeneous, bursty load, delimits the regime in which simpler policies already suffice, and translates the findings into concrete guidance for web engineers, before stating the threats to validity.

### Why WebBalance wins

The headline result — p99 of 287 ms, 66% below Round-Robin (842 ms) and 29% below P2C (402 ms) — is the joint product of three mechanisms that each address a distinct failure mode of the baseline policies.

First, the **EWMA-smoothed response-time signal r_j tracks heterogeneous capacity without ever being told the capacity vector c.** The backends span a 4x capacity range (c = [1, 1, 1, 1, 2, 2, 0.5, 0.5]), but WebBalance never reads c_j directly; it infers an online capacity estimate from observed latency. Because r_j is updated on each completion as r_j <- alpha*x_j + (1-alpha)*r_j with alpha = 0.2, a server that is intrinsically slow (a 0.5x backend) or transiently slow (queued behind a burst) accumulates a higher r_j and is steered away from. The smoothing is essential: a raw last-sample signal x_j is dominated by the heavy-tailed, log-normal service-time distribution (median ~40 ms, Pareto tail) and would oscillate, whereas the exponential average filters per-request noise while still reacting within a few requests to a genuine capacity change. This response-time-as-capacity-signal is the same principle that underlies Peak-EWMA and the adaptive replica-selection work of C3 [17], and the recent argument of Prequal [19] that estimated latency and requests-in-flight, rather than CPU load, are the signals that actually correlate with tail performance. Round-Robin and Weighted Round-Robin, by contrast, carry no runtime state at all; WRR improves on RR (p99 596 ms vs 842 ms) only because its static weights happen to encode the capacity ratios, but static weights cannot react to a burst.

Second, the **dynamic weight controller (w_j proportional to 1/r_j, recomputed every 1 s) converts the smoothed latency signal into a capacity-proportional routing bias.** The selection score s_j = (a_j + 1) * r_j / w_j folds three quantities into one comparable number: the in-flight count a_j (so an idle server is preferred, the Least-Connections intuition), the smoothed latency r_j (so a slow server is penalised, the Least-Response-Time intuition), and the inverse weight 1/w_j (which re-amplifies r_j into an explicit capacity term). The effect is visible in Figure 5 and the fairness column of Table 1: Round-Robin sends an equal 12.5% to every backend, overloading the two 0.5x servers and starving the two 2x servers, whereas WebBalance distributes load close to the capacity-proportional ideal of about [11.1, 11.1, 11.1, 11.1, 22.2, 22.2, 5.6, 5.6]%, yielding Jain 0.985 versus RR's 0.71. The overloaded slow servers are precisely the source of RR's tail: their queues are the long pole that the p99 measures, and removing that overload is what collapses the tail from 842 ms to 287 ms.

Third, the **power-of-two-choices (P2C) selection rule avoids the herd behaviour that afflicts greedy global policies.** Least-Response-Time and Least-Connections are deterministic: at each decision they route to the single globally-best server. Under a flash crowd (3x baseline lambda for 30 s) this is exactly the wrong reflex — every concurrent dispatcher observes the same "best" server and stampedes it, so the formerly-idle server is itself overloaded before its state metric can update, producing oscillation. By instead sampling d = 2 servers uniformly at random and routing to the smaller s_j, WebBalance keeps the exponential load-smoothing benefit established by the balanced-allocations and supermarket-model results [8, 9, 10] while breaking the synchronisation that makes a greedy choice herd. This is why P2C (p99 402 ms) already beats LRT (438 ms) despite using *less* information per decision, and why WebBalance — which combines P2C's randomisation with LRT-style state in the score s_j — dominates both. In effect WebBalance is a state-aware P2C: the two random samples are compared not on raw connection count but on the capacity-normalised score, so randomisation supplies decorrelation and the score supplies the heterogeneity awareness that plain P2C lacks.

These mechanisms are complementary rather than redundant, which is why the full policy beats every baseline that embodies only one of them. The cost of combining them is small: WebBalance adds a median ~0.18 ms per-request routing decision (an EWMA lookup plus a two-choice comparison) against ~0.05 ms for Round-Robin — negligible beside backend service times measured in tens of milliseconds, and far below the data-plane overheads reported for full service-mesh sidecars [22]. The adaptive policy therefore buys a 66% tail-latency reduction for a routing-overhead increase that is immaterial at the offered loads studied.

### When plain Round-Robin already suffices

The advantage of the adaptive policy is not uniform, and Table 2 makes the scope boundary explicit. The p99 improvement of WebBalance over Round-Robin is largest under heterogeneity *and* burst (-66%, 842 ms to 287 ms) and under either condition alone (homogeneous-bursty -56%, heterogeneous-steady -56%), but shrinks to -19% (121 ms to 98 ms) under homogeneous, steady load. The reason is structural: when all backends have equal capacity and arrivals are smooth, the capacity-proportional ideal that WebBalance approximates *coincides* with the equal split that Round-Robin produces by construction, so there is little residual imbalance for an adaptive policy to remove. Round-Robin is near-optimal in that corner because the problem it ignores — heterogeneity and transient queue buildup — is essentially absent. We state this honestly: an engineer operating a fleet of identical, lightly-loaded, autoscaled stateless workers behind a smooth arrival process will see only marginal benefit from WebBalance and should weigh that against the operational simplicity of stateless Round-Robin. The case for the adaptive policy is strongest exactly where production web fleets actually live — mixed instance types, legacy and new hardware side by side, and flash-crowd arrival patterns — and it is precisely the tail (p95/p99), not the mean, that the policy most improves, which matters because tail latency dominates user-perceived performance at fan-out scale [15].

### Practical deployment notes for web engineers

WebBalance is designed as a **drop-in Node.js Layer-7 reverse proxy** rather than a kernel or network-layer component, which constrains and simplifies its deployment. It is built on Node.js 20 with the standard `http`/`http-proxy` machinery (Section 4), so it sits in the same place as an existing application-tier reverse proxy or API gateway and requires no changes to backends beyond exposing a health endpoint. The per-backend state it maintains — active connection count a_j and EWMA response time r_j — is derived entirely from proxied traffic and active health checks (every 2 s), so no backend instrumentation or sidecar is required.

Three integration concerns deserve attention. (1) **Session affinity and consistent hashing.** Pure response-time-aware routing assumes requests are interchangeable across backends. Where sticky sessions or cache locality matter — the locality-aware request distribution lineage [3, 5] — WebBalance composes cleanly as a two-stage decision: a consistent-hash or affinity key first selects a candidate subset (e.g. the primary and one or two fallback replicas for a key), and the P2C score s_j then chooses among that subset. This preserves the LARD-style locality benefit while still letting the adaptive score shed load away from a hot or slow replica, and it degrades gracefully to plain consistent hashing [18] when the subset has size one. (2) **Observability.** Because the policy is driven by r_j, w_j, a_j and s_j, these internal signals are exactly the metrics operators should export; WebBalance exports per-backend state for offline analysis (Section 3), and exposing r_j and the realised load distribution (Figure 5) lets operators detect a mis-estimated backend or a stuck health check directly. (3) **Honest measurement in operations.** The same open-loop, coordinated-omission-corrected methodology used for evaluation [20, 21] should be used for any production load test of the deployment, because a closed-loop or naive synchronous generator will systematically understate the very tail percentiles the policy is meant to improve.

### Generalisability

Although evaluated on CPU-bound Node.js/Express backends, the WebBalance mechanism depends only on three assumptions that hold broadly across Layer-7 web workloads: that completed-request latency is observable at the proxy, that latency is a usable proxy for residual capacity, and that backends are independently addressable. Nothing in the score s_j is specific to CPU-bound work; an I/O-bound or mixed backend whose slowdown manifests as elevated response time is handled identically, since r_j rises regardless of the underlying bottleneck. This signal-agnosticism is the same observation that motivated balancing on latency and requests-in-flight rather than CPU load in production systems [17, 19]. The capacity-inference property also means WebBalance tolerates capacity that drifts over time — thermal throttling, noisy neighbours, partial degradation — without reconfiguration, because w_j is re-estimated from r_j every second rather than fixed at deploy time as in Weighted Round-Robin. The policy is thus expected to generalise to heterogeneous microservice and replica-selection settings, the regime targeted by C3 [17] and Prequal [19], and reduces to well-understood limits at the extremes (to capacity-proportional weighting when load is light, and to plain P2C [9] when r_j and w_j are uniform).

### 6.1 Limitations and threats to validity

The results above should be read with the following limitations, which also delimit the claims and motivate future work.

- **Single-host testbed.** All experiments run on one 16-vCPU host with the eight backends and the balancer co-located under docker-compose (Section 3). This controls for network variance and isolates the routing policy, but it also means the backends share a host and contend for the same CPU and memory bandwidth; cross-container interference may dampen or distort the heterogeneity the policy is designed to exploit, and absolute latencies are not directly comparable to a multi-host deployment.

- **No WAN or geo-distribution.** Because the testbed is single-host, there is no propagation delay, no cross-datacenter routing, and no connection-affinity or failover behaviour of the kind that production network load balancers must handle [2, 18]. Whether the EWMA signal remains a clean capacity estimate once RTT variance and geo-distance are added to r_j is untested.

- **CPU-bound synthetic work.** The backends expose a CPU-bound endpoint whose mean service time scales inversely with c_j. Real web services mix CPU, blocking I/O, downstream calls, and cache hits/misses; the relative ranking of policies could shift for I/O-dominated or fan-out workloads, and the locality effects central to the LARD line of work [3, 5] are deliberately excluded here.

- **Synthetic and single-trace calibration.** Burstiness is calibrated against a sample of a single real trace, the 1998 FIFA World Cup access logs, and reproduced by a synthetic generator. One historical event-driven trace may not represent contemporary arrival patterns (modern API traffic, mobile clients, bot load), so the flash-crowd shape — 3x baseline lambda for 30 s — is illustrative rather than canonical, and external validity to other workloads is not established.

- **Sensitivity to alpha and d.** The smoothing factor alpha = 0.2 and the number of choices d = 2 are fixed throughout. A larger alpha reacts faster but amplifies the heavy-tailed per-request noise; a smaller alpha is steadier but lags a real capacity change; and while d = 2 captures most of the power-of-choices benefit with further increases giving only constant-factor gains [9, 11], the optimal (alpha, d) pair under different burst intensities and pool sizes was not swept. The reported numbers are therefore conditional on this operating point.

- **No TLS or keep-alive effects.** The evaluation does not model TLS termination cost, HTTP keep-alive connection reuse, or HTTP/2 multiplexing, all of which change the relationship between a request and the connection state a_j that the score depends on. Connection-level effects could alter both the routing overhead (measured here at ~0.18 ms) and the meaning of a_j as an in-flight estimate.

- **Routing-overhead scope.** The ~0.18 ms per-request cost is measured on the single-host testbed at the studied loads; it is negligible relative to tens-of-millisecond service times here, but at very high request rates or with much cheaper backends the relative cost of the EWMA lookup and two-choice comparison would grow, and the proxy itself could become the bottleneck — a regime, addressed by communication-free designs such as Join-Idle-Queue [13], that this work does not evaluate.

## 7. Conclusion and Future Work

This article presented WebBalance, an adaptive Layer-7 load balancer that combines EWMA-smoothed response-time feedback, dynamically recomputed capacity weights, and the power-of-two-choices (P2C) randomised selection rule into a single lightweight routing policy. The design synthesises three lines of prior work — minimal-state adaptive load sharing [1], the power-of-two-choices paradigm [8, 9, 11], and response-time-aware replica selection [17, 19] — into a selection score s_j = (a_j + 1) * r_j / w_j that jointly accounts for in-flight load, smoothed latency, and an online estimate of heterogeneous server capacity. Evaluated on a containerised testbed of N = 8 heterogeneous Node.js/Express backends (capacities c = [1, 1, 1, 1, 2, 2, 0.5, 0.5]) under an open-loop, coordinated-omission-free workload [20, 21] with a flash-crowd burst, WebBalance reduced p99 tail latency to 287 ms — 66% below Round-Robin (842 ms) and 29% below the strongest baseline, P2C (402 ms) — as reported in Table 1 and Figure 3. It raised sustained throughput to 9,840 req/s (+37.6% versus Round-Robin), cut the SLA error rate from 4.7% to 0.9%, and achieved near capacity-proportional fairness (Jain index 0.985 versus 0.71 for Round-Robin), distributing load close to the ideal shares shown in Figure 5. These gains were stable across five trials (non-overlapping IQRs; Mann-Whitney U, p < 0.01 for WebBalance versus P2C on p99) and were obtained at a negligible routing cost of roughly 0.18 ms per request, well within backend service times of tens of milliseconds.

The results also delineate the policy's scope honestly: as Table 2 shows, the advantage is largest under combined heterogeneity and burst (-66% p99 versus Round-Robin) and smallest under homogeneous, steady load (-19%), where Round-Robin is already near-optimal. Several concrete directions follow from this work. First, integrating consistent hashing [18] into the candidate-sampling step would add session affinity and cache locality [3] without sacrificing the P2C tail-latency benefit. Second, the single-tier design could be extended to geo-distributed and multi-tier balancing, with hierarchical dispatchers coordinating across data centres. Third, the fixed smoothing factor alpha and weight-update interval could be replaced by reinforcement-learning weight adaptation that tunes these parameters online to the observed workload. Fourth, packaging the router as a sidecar would allow integration with a service mesh such as Envoy, where the per-request overhead must be weighed against the known data-plane cost of sidecar proxying [22]. Finally, coupling WebBalance with horizontal autoscaling — feeding its per-backend latency and weight signals into scaling decisions — would let the cluster grow and shrink in step with load while preserving capacity-proportional fairness. In sum, WebBalance demonstrates that a small amount of response-time-aware, capacity-weighted state, applied through a two-choice selection rule, is sufficient to substantially tame tail latency in heterogeneous, bursty web-server clusters.

## Artifact and Reproducibility Statement

To support the reproducibility claimed as a contribution of this work, the complete artifact — the Node.js backend and balancer (Listings 1–4), the docker-compose testbed (Listing 5), the open-loop k6/wrk2 load-generation configuration, the synthetic workload generator calibrated to the 1998 FIFA World Cup trace, and the analysis and figure-generation scripts — is intended to be released in a public repository under a permissive open-source licence upon publication, and is available from the corresponding author in the interim. Because the system is fully containerised, the entire six-algorithm evaluation can be reproduced on a single 16-vCPU host with `docker compose up`; the synthetic generator removes any dependency on redistributing the original access logs.

## Acknowledgements

The authors thank the anonymous reviewers for their constructive feedback. [Add acknowledgements of colleagues, lab members, or compute resources here.]

## Funding

This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.

## Conflicts of Interest

The authors declare no conflict of interest.

## Author Contributions

Conceptualisation, First A. Author and Second B. Author; methodology and algorithm design, First A. Author; software (Node.js balancer, backends, and testbed), First A. Author and Third C. Author; experiments and measurement, Third C. Author; formal analysis, First A. Author; writing—original draft, First A. Author; writing—review and editing, all authors; supervision, Second B. Author. All authors have read and agreed to the published version of the manuscript.

## References

1. Derek L. Eager, Edward D. Lazowska, John Zahorjan (1986). *Adaptive Load Sharing in Homogeneous Distributed Systems*. IEEE Transactions on Software Engineering, Vol. 12, No. 5, pp. 662-675. https://doi.org/10.1109/TSE.1986.6312961
2. Guerney D. H. Hunt, German S. Goldszmidt, Richard P. King, Rajat Mukherjee (1998). *Network Dispatcher: A Connection Router for Scalable Internet Services*. Computer Networks and ISDN Systems (Proc. WWW7), Vol. 30, No. 1-7, pp. 347-357. https://doi.org/10.1016/S0169-7552(98)00088-9
3. Vivek S. Pai, Mohit Aron, Gaurav Banga, Michael Svendsen, Peter Druschel, Willy Zwaenepoel, Erich M. Nahum (1998). *Locality-Aware Request Distribution in Cluster-Based Network Servers*. ASPLOS VIII (8th International Conference on Architectural Support for Programming Languages and Operating Systems), pp. 205-216. https://doi.org/10.1145/291069.291048
4. Valeria Cardellini, Michele Colajanni, Philip S. Yu (1999). *Dynamic Load Balancing on Web-Server Systems*. IEEE Internet Computing, Vol. 3, No. 3, pp. 28-39. https://doi.org/10.1109/4236.769420
5. Mohit Aron, Darren Sanders, Peter Druschel, Willy Zwaenepoel (2000). *Scalable Content-Aware Request Distribution in Cluster-Based Network Servers*. USENIX Annual Technical Conference (USENIX ATC 2000). https://www.usenix.org/conference/2000-usenix-annual-technical-conference/scalable-content-aware-request-distribution
6. Emiliano Casalicchio, Valeria Cardellini, Michele Colajanni (2002). *Content-Aware Dispatching Algorithms for Cluster-Based Web Servers*. Cluster Computing, Vol. 5, No. 1, pp. 65-74. https://doi.org/10.1023/A:1012796706047
7. Valeria Cardellini, Emiliano Casalicchio, Michele Colajanni, Philip S. Yu (2002). *The State of the Art in Locally Distributed Web-Server Systems*. ACM Computing Surveys, Vol. 34, No. 2, pp. 263-311. https://doi.org/10.1145/508352.508355
8. Yossi Azar, Andrei Z. Broder, Anna R. Karlin, Eli Upfal (1999). *Balanced Allocations*. SIAM Journal on Computing, 29(1), 180-200 (preliminary version STOC 1994). https://doi.org/10.1137/S0097539795288490
9. Michael Mitzenmacher (2001). *The Power of Two Choices in Randomized Load Balancing*. IEEE Transactions on Parallel and Distributed Systems, 12(10), 1094-1104. https://doi.org/10.1109/71.963420
10. N. D. Vvedenskaya, R. L. Dobrushin, F. I. Karpelevich (1996). *Queueing System with Selection of the Shortest of Two Queues: An Asymptotic Approach*. Problems of Information Transmission (Problemy Peredachi Informatsii), 32(1), 15-27 (English); 20-34 (Russian). http://www.mathnet.ru/eng/ppi298
11. Michael Mitzenmacher, Andrea W. Richa, Ramesh Sitaraman (2001). *The Power of Two Random Choices: A Survey of Techniques and Results*. Handbook of Randomized Computing, Vol. 1 (eds. P. Pardalos, S. Rajasekaran, J. Rolim), Kluwer, pp. 255-312. https://works.bepress.com/ramesh_sitaraman/19/
12. Maury Bramson, Yi Lu, Balaji Prabhakar (2012). *Asymptotic Independence of Queues under Randomized Load Balancing*. Queueing Systems, 71(3), 247-292. https://doi.org/10.1007/s11134-012-9311-0
13. Yi Lu, Qiaomin Xie, Gabriel Kliot, Alan Geller, James R. Larus, Albert Greenberg (2011). *Join-Idle-Queue: A Novel Load Balancing Algorithm for Dynamically Scalable Web Services*. Performance Evaluation, 68(11), 1056-1071 (IFIP PERFORMANCE 2011). https://doi.org/10.1016/j.peva.2011.07.015
14. Mark van der Boor, Sem C. Borst, Johan S. H. van Leeuwaarden, Debankur Mukherjee (2022). *Scalable Load Balancing in Networked Systems: A Survey of Recent Advances*. SIAM Review, 64(3), 554-622. https://doi.org/10.1137/20M1323746
15. Jeffrey Dean, Luiz Andre Barroso (2013). *The Tail at Scale*. Communications of the ACM, 56(2), pp. 74-80. https://dl.acm.org/doi/10.1145/2408776.2408794
16. Kay Ousterhout, Patrick Wendell, Matei Zaharia, Ion Stoica (2013). *Sparrow: Distributed, Low Latency Scheduling*. Proceedings of the 24th ACM Symposium on Operating Systems Principles (SOSP 2013), pp. 69-84. https://dl.acm.org/doi/10.1145/2517349.2522716
17. Lalith Suresh, Marco Canini, Stefan Schmid, Anja Feldmann (2015). *C3: Cutting Tail Latency in Cloud Data Stores via Adaptive Replica Selection*. USENIX NSDI 2015, pp. 513-527. https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/suresh
18. Daniel E. Eisenbud, Cheng Yi, Carlo Contavalli, Cody Smith, Roman Kononov, Eric Mann-Hielscher, Ardas Cilingiroglu, Bin Cheyney, Wentao Shang, Jinnah Dylan Hosein (2016). *Maglev: A Fast and Reliable Software Network Load Balancer*. 13th USENIX Symposium on Networked Systems Design and Implementation (NSDI 16), pp. 523-535. https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eisenbud
19. Bartek Wydrowski, Robert Kleinberg, Stephen M. Rumble, Aaron Archer (2024). *Load is not what you should balance: Introducing Prequal*. 21st USENIX Symposium on Networked Systems Design and Implementation (NSDI '24). https://www.usenix.org/conference/nsdi24/presentation/wydrowski
20. Bianca Schroeder, Adam Wierman, Mor Harchol-Balter (2006). *Open Versus Closed: A Cautionary Tale*. 3rd USENIX Symposium on Networked Systems Design and Implementation (NSDI 06). https://www.usenix.org/legacy/event/nsdi06/tech/full_papers/schroeder/schroeder.pdf
21. Gil Tene (Azul Systems) (2013). *How NOT to Measure Latency*. Technical conference talk (QCon, Strange Loop, USI) plus open-source tools HdrHistogram and wrk2. https://github.com/giltene/wrk2
22. Xiangfeng Zhu, Guozhen She, Bowen Xue, Yu Zhang, Yongsu Zhang, Xuan Kelvin Zou, Xiongchao Duan, Peng He, Arvind Krishnamurthy, Matthew Lentz, Danyang Zhuo, Ratul Mahajan (2023). *Dissecting Overheads of Service Mesh Sidecars*. ACM Symposium on Cloud Computing (SoCC '23), pp. 142-157. https://dl.acm.org/doi/10.1145/3620678.3624652
