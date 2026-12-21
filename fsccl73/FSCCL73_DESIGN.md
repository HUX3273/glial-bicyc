# FSCCL-73 — Pareto-Dominance Functional Event Memory (PDFEM)

Status: design + isolated implementation only. No H6 training path is changed.

## 1. Research question

Can Glia learn which update events are jointly harmful to old and current function, then selectively suppress only those events when a related functional state recurs, without estimating a calibrated scalar damage magnitude?

This targets the FSCCL loop: functional state -> historical update consequence -> associative memory -> state-conditioned reactivation -> update arbitration.

## 2. Evidence boundary

- FSCCL-71: consequence signals retained ranking information but failed magnitude calibration. PDFEM therefore stores outcome signs, not damage magnitudes.
- FSCCL-72: historical BN/readout snapshots are not portable across shared-parameter drift. PDFEM stores no BN, classifier, checkpoint, old image, or old activation.
- Existing APG stores event-gated activity covariance and routes feature gradients. PDFEM atoms are observed update directions admitted only when paired functional outcomes are Pareto-dominated.
- Existing ECAF/ECAF-R/ECAF-R3 use Fisher/readout geometry, posterior relation losses, or prototype relations; prior results show retention/plasticity costs and no robust A_last gain.
- Gradient projection is established. The novelty hypothesis is the state-conditioned, outcome-labelled event admission rule, not projection itself.

## 3. Event representation

For each causally evaluated update event e, store E_e=(z_e,a_e,s_old,e,s_new,e).

- z_e: normalized current functional-state key, e.g. batch-mean H6 64-D feature.
- a_e: normalized feature-gradient/update direction (64-D).
- s_old,e in {-1,+1}: sign of measured change in old-function utility caused by this update.
- s_new,e in {-1,+1}: sign of measured change in current/new-function utility caused by the same update.

No magnitude is stored. No old sample or checkpoint is stored.

An event is suppressible only if s_old=-1 AND s_new=-1. A trade-off event (old harmed, new helped) is not suppressed. This conservative rule avoids inventing a scalar exchange rate between retention and plasticity.

## 4. Retrieval and arbitration

At current state z and candidate feature-gradient direction g, retrieve events by state similarity and positive action alignment. Let w_e be normalized weights over retrieved dominated events. Build K(z,g)=sum_e w_e a_e a_e^T and P(z,g)=I-clip_spectral(K, max_eigenvalue=1). Then g_glia=P(z,g)g.

The PSD spectral cap ensures 0 <= P <= I. The operator only attenuates directions resembling previously observed Pareto-dominated update events. If no matching event exists, P=I exactly. It does not globally freeze old-sensitive directions and does not penalize a productive old/new trade-off.

The implementation is feature-space (64-D), not full parameter-space. It can be inserted at the feature-gradient boundary used by APG, but remains a separate sibling module until the information gate passes.

## 5. Critical unresolved measurement problem

The rule is only as valid as its event labels. Current-task loss change is observable on the current stream. True old-task utility change is not directly observable without old inputs. The event-label pipeline MUST be audited before any training experiment.

Allowed Gate-0 candidate: transient paired counterfactual measurement on a non-training diagnostic stream only if the existing protocol authorizes it; do not retain images. If no legitimate old-function measurement is available without violating exemplar-free constraints or perturbing H6, stop and report the observability gap. Do not substitute teacher response on new-task inputs and call it old-task retention.

## 6. Novelty and related work

- Gradient projection is established (including Prompt Gradient Projection, ICLR 2024). PDFEM's novelty hypothesis is causal event memory and conservative Pareto-dominance admission, not projection.
- Hess et al. (PMLR 2024) distinguish objective approximation from optimization-trajectory control and discuss stability gaps. PDFEM is a trajectory-level arbitration hypothesis.
- Dohare et al., Nature 2024 show loss of plasticity in deep continual learning and continual backprop as a diversity intervention. PDFEM must report acquisition/plasticity, not only forgetting.
- Astrocyte-gated multi-timescale plasticity (Frontiers in Neuroscience 2025) already combines eligibility traces and slow astrocytic gating in SNNs. A generic slow gate is not novel; PDFEM requires outcome-labelled, state-conditioned event retrieval.

## 7. Gate sequence

### Gate 0 — outcome observability and information
1. Prove paired old/new outcome labels refer to actual functional utilities, not current-batch proxies.
2. Verify labels are caused by the same candidate update (paired before/after, deterministic replay, no optimizer-state mismatch).
3. On held-out event streams, compare state+action retrieval with state-shuffled, action-shuffled, random-event and no-memory controls.
4. Measure sign accuracy, dominated-event precision/recall, coverage, and memory bytes. No magnitude regression.
5. If true old-function labels cannot be produced under exemplar-free/no-H6-perturbation constraints, stop.

### Gate 1 — isolated causal operator
Only if Gate 0 passes: same candidate gradients, compare identity, random matched-rank projection, PDFEM and shuffled-event PDFEM. Verify the applied operator and exact identity at zero memory. No 200-epoch run yet.

### Gate 2 — continual-learning training
Only after Gate 1: sibling approach, H6 untouched; 10-epoch smoke, 30-epoch paired seeds, then 200-epoch only on a preregistered candidate. Report official A_inc/A_last/Forget, per-task results, old-function damage, current acquisition, plasticity and memory cost. No task-ID routing or task-specific thresholds.

## 8. Stop conditions

- No valid old-function consequence labels -> STOP, no controller.
- Retrieval does not beat shuffled controls -> STOP, no training.
- PDFEM does not beat random matched-rank projection -> no FSCCL-specific claim.
- Acquisition decreases while retention rises, or 200-epoch fails official BiCyc -> NO-GO for this implementation.
- H6 source files and official BiCyc remain untouched.

## 9. Implementation contract

src/approach/functional_event_memory.py is an isolated, dependency-light Torch module. It contains no data loader, task ID, optimizer, or file I/O. Unit tests cover identity, sign admission, state/action conditioning, PSD bounds, and memory cap.
