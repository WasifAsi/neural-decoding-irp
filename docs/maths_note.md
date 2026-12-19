# Maths note — the harm estimate, Propositions 1–3, and what B4 must check

*Step B4.1 (explanation and derivation, no code). Source: Methodology v5,
`Neural_Movement_Decoding/Report/Methodology/Methodology_v5/main.tex` (identical to `main.pdf` and
`Final reports/Methodology.pdf`): §"Model and alignment", §"Calibration support and the harm estimate",
§"Formal basis", §"Simulation study", Appendix "Planned Formal Results".*

*Version 2 (2026-12-15): Wasif's decisions on version 1 applied (§6); derivation of Proposition 3 for the
trajectory-means surrogate added (§5). §5.4 is the **fixed formula** that Gate A check A4 compares against;
it was written and committed before any simulation code.*

---

## 1. The harm formula in plain words

### The setting

- Source-fitted PCA turns activity into $d$ **patterns** $z$ (16 numbers per time bin).
- A fixed decoder turns patterns into velocity: $\hat v = Wz + b$.
- On a new day, a small **adapter** $A$ (a 16 × 16 matrix) corrects the patterns before the decoder:

$$\hat v_A(z) = W(I + A)z + b \qquad (A = 0 \text{ means "no adaptation"})$$

- So for any pattern vector $z$, the update **changes the prediction by exactly $WAz$**.

### The harm estimate

$$R(A)=\frac{\operatorname{tr}\!\left(W A\, H_C^{1/2} Q_O H_C^{1/2} A^{\mathsf T} W^{\mathsf T}\right)}{V_S+\epsilon}
\qquad\text{(eq:risk)}$$

**In one sentence:** $R(A)$ is the average squared change that the update makes to the velocity
predictions of the **omitted** movements, counting only the part of the update that acts on patterns the
calibration trials **did not exercise well**, scaled by the size of normal velocities.

It multiplies three ingredients, and all three must be large for $R$ to be large:

| Ingredient | Symbol | Question it answers |
|---|---|---|
| Weak support | $H_C$ | Did calibration leave this pattern unchecked? |
| Omitted use | $Q_O$ | Do the omitted movements actually use this pattern? |
| Decoder sensitivity | $W$ (with $A$) | Does changing this pattern move the predicted velocity? |

An analogy: you re-tune a radio using only two stations. Knobs that those two stations never exercised
could be anywhere after tuning, and nobody checked. $R$ asks: *how much did I turn the unchecked knobs, and
do the stations I did not test depend on them?*

### Small worked example (2 patterns, 2 velocity components)

Take $d = 2$ patterns, $W = I$ (pattern 1 drives $v_x$, pattern 2 drives $v_y$), $V_S = 1$, $\epsilon \approx 0$.

- Calibration exercises pattern 1 strongly and pattern 2 weakly: $\bar\lambda_1 = 1$, $\bar\lambda_2 = 0.01$.
- $n = 10$ calibration trials in total, $\tau = 1$, so the weak-support weights are

$$h_1=\frac{\tau}{n\bar\lambda_1+\tau}=\frac{1}{11}=0.09,\qquad h_2=\frac{1}{10\cdot0.01+1}=0.91 .$$

  Pattern 1 is well checked (weight ≈ 0); pattern 2 is barely checked (weight ≈ 1).
- Omitted movements use pattern 2 much more than pattern 1: $Q_O=\operatorname{diag}(0.2,\ 1)$.

When everything is diagonal, the formula reduces to $R=\sum_j a_j^2\,h_j\,q_j$ (with $a_j$ the update on pattern $j$):

| Update $A$ | Raw squared change for omitted movements ($\sum_j a_j^2 q_j$) | Harm estimate $R$ | Reading |
|---|---|---|---|
| $\operatorname{diag}(0.1,\ 0.3)$ | 0.0020 + 0.0900 = **0.092** | 0.00018 + 0.0818 = **0.082** | Almost all the change is on the unchecked pattern 2 → warning |
| $\operatorname{diag}(0.3,\ 0)$ | 0.090 × 0.2 = **0.018** | 0.09 × 0.09 × 0.2 = **0.0016** | The change is on the well-checked pattern 1 → trusted |

$R = 0.082$ means the unchecked part of the first update moves the omitted predictions by about
$\sqrt{0.082}\approx 0.29$ of a typical source velocity. That is a warning to be tested, not proof of harm:
the change might also be a correction that was needed.

### Propositions 1–4 in plain words

- **Proposition 1 (calibration-equivalent updates).** If a pattern direction is *never* active in the
  calibration samples (it is in the null space $\mathcal N$), then any extra update $B P_{\mathcal N}$ on that
  direction leaves the fitting objective's data term **exactly unchanged**: calibration cannot tell those
  updates apart. Yet such an update changes the omitted movements' predictions by $W B P_{\mathcal N} z$.
  *Calibration is blind to it, the omitted movements are not.*
- **Proposition 2 (meaning of the score).** When every *active* direction is very well supported
  ($\tau/(n\bar\lambda_j)\to 0$), the weights $H_C$ become an on/off switch: 1 on never-active directions and
  0 on all others ($H_C \to P_{\ker \bar S_C}$). Then $R(A)$ becomes exactly the mean squared change in
  omitted predictions caused by the blind part of the update, divided by $V_S+\epsilon$.
- **Proposition 3 (derived in §5 for the surrogate).** Directions that are weakly excited get only part of
  their needed correction, a systematic shrink (new, §5.2), and noise. Harm appears where these outweigh the
  gained correction.
- **Proposition 4 (to be derived).** Along weak directions, calibration data cannot reveal the needed
  correction $b_j$, so no rule that sees only calibration data can always decide correctly whether to accept
  or restrict an update.

---

## 2. Every symbol

| Symbol | Meaning | Shape / units | Where it comes from |
|---|---|---|---|
| $x_t$ | Preprocessed activity in time bin $t$ | 92 (Chewie) | `data.py` + source preprocessing |
| $z_t = f(x_t)$ | Shared patterns (source-fitted PCA) | $d = 16$ | `model.py` |
| $W$, $b$ | Fixed ridge decoder: $\hat v = Wz + b$ | $W$: 2 × 16 | `model.py`, source session |
| $A$ | Residual adapter | 16 × 16 | fitted on calibration |
| $A_0$ | Base update: $\arg\min_A D(A)+\lambda_0\lVert A\rVert_F^2$ | 16 × 16 | eq:fit0 |
| $A^\ast$ | The correct adapter (known only in simulation) | 16 × 16 | simulation ground truth |
| $A_\gamma$ | Update fitted with the selective penalty $\gamma R(A)$ | 16 × 16 | eq:fitg |
| $D(A)$ | MMD between adjusted calibration activity and source activity with the same direction mix | scalar | `adapters.py` |
| $\lambda_0$ | Stabilising (ridge) penalty on $A$ in the MMD objective | scalar | tuned on development data |
| $\lambda_0'$ | Ridge penalty of the **surrogate**, in the per-point scale of §5.1 (equals $\lambda_0/N$ if the surrogate is written as a sum over points) | scalar | set directly in simulation |
| $C$, $O$ | Calibrated and omitted directions | sets of directions | budget grid, decision 7 |
| $r$ | Calibration trials per direction | 1, 2, 4, 6 | decision 7 |
| $n$ | **Total** calibration trials, $n = r\lvert C\rvert$ (decided, §5.6) | count | decision 7 |
| $T$ | Time bins per trial | 20 | decision 6 |
| $N$ | Calibration trajectory points, $N = \lvert C\rvert T$ | count | |
| $m_{kt}$ | Direction-averaged calibration pattern trajectory (direction $k$, bin $t$) | 16 | target calibration trials |
| $\bar S_C$ | Excitation matrix: $\frac{1}{\lvert C\rvert}\sum_{k\in C}\frac1T\sum_t m_{kt}m_{kt}^{\mathsf T}$ (uncentred) | 16 × 16 | eq:sbar |
| $\bar U$, $\bar\lambda_j$ | Eigenvectors and eigenvalues of $\bar S_C$; small $\bar\lambda_j$ = weakly excited | 16 × 16; 16 | eigen-decomposition |
| $\bar u_j$ | $j$-th eigenvector (one pattern direction) | 16 | |
| $S_C$ | All-bin second moment of calibration samples, $= \bar S_C + \bar V_C$ (balanced trials) | 16 × 16 | eq:sc |
| $\bar V_C$ | Within-direction (trial-to-trial) second moment | 16 × 16 | eq:sc |
| $\sigma_j^2$ | Trial-to-trial variance along $\bar u_j$ per bin, $\bar u_j^{\mathsf T}\bar V_C\bar u_j$ | | §5.1 |
| $s_j$ | Noise variance of one calibration **mean** along $\bar u_j$: $s_j=\sigma_j^2/r$ | | §5.1 |
| $\tau$ | Support threshold: where $H_C$ switches from ≈ 1 to ≈ 0 | scalar | tuned |
| $H_C$ | Weak-support weights $\bar U\operatorname{diag}\big(\tau/(n\bar\lambda_j+\tau)\big)\bar U^{\mathsf T}$ | 16 × 16 | eq:support |
| $Q_O$ | **Uncentred second moment of source patterns over all trials and time bins of the omitted directions** (decided): $\frac{1}{\lvert O\rvert}\sum_{k\in O}\frac{1}{N_kT}\sum_{r,t}z_{rt}z_{rt}^{\mathsf T}$ | 16 × 16 | source session |
| $Q_O^{\mathrm{tgt}}$ | The same on the **target** test trials of the omitted directions (what actual harm depends on; known in simulation) | 16 × 16 | §5.4 |
| $V_S$ | Mean squared source velocity (makes $R$ unit-free) | velocity² | source session |
| $\epsilon$, $\epsilon_w$ | Small constants against division by zero | scalar | **values still to set** (e.g. $10^{-8}V_S$) |
| $\mathcal N$, $P_{\mathcal N}$ | Null space of the matrix the objective's data term depends on, and its projector | subspace; 16 × 16 | Prop. 1 |
| $R(A)$, $R_{\mathrm{MA}}$ | Harm estimate; method-agnostic form | unit-free | eq:risk, eq:ma |
| $b_j$ | Needed correction along $\bar u_j$: $b_j=\beta_j$, the diagonal entry of $A^\ast$ in the $\bar U$ basis | scalar | §5.1 |
| $\rho_j$ | Share of the needed correction kept: $\bar\lambda_j/(\bar\lambda_j+s_j+\lambda_0')$ | 0–1 | §5.2 |
| $\kappa_j$ | Systematic shrink from noisy calibration means: $s_j/(\bar\lambda_j+s_j+\lambda_0')$ | 0–1 | §5.2 (new) |
| $v_j$ | Noise variance added to omitted predictions through column $j$ of $A_0$ (relative to $w_j$) | | §5.3 |
| $w_j$ | Decoder sensitivity of pattern direction $\bar u_j$: $\bar u_j^{\mathsf T}W^{\mathsf T}W\bar u_j$ | | §5.4 |
| $q_j$ | Omitted-movement use of $\bar u_j$ on target test data: $\bar u_j^{\mathsf T}Q_O^{\mathrm{tgt}}\bar u_j$ | | §5.4 |
| $c_j$ | Decoder-weighted omitted content: $c_j = w_j q_j$ | | §5.4 |
| $\mathrm{RMSE}_k$, $E_O$, $E_C$ | Test error per direction; mean over omitted / calibrated directions | velocity | metrics |
| $\Delta_O$, $\Delta^{(2)}_O$, $h$ | Change in omitted error vs no adaptation (RMSE, squared-RMSE); harm indicator | | eq:delta, eq:decomp |

---

## 3. What `simulate.py` must create, and what Gate A checks

### Design: simulate in pattern space

The propositions are stated for fixed $f$ and $W$ (assumption A2), so the simulator works directly in the
16-dimensional pattern space $z$ (no spikes, no PCA). This gives exact control over every quantity in §5.

### What it must generate (fixed, saved seeds)

| Piece | What | Controlled by |
|---|---|---|
| Source trajectories | Direction means for 8 directions × 20 bins × 16 patterns, built from chosen orthonormal directions $\bar u_j$ | which directions express which $\bar u_j$ |
| Trial variability | Per-trial noise around the means, variance $\sigma_j^2$ along $\bar u_j$; **independent across trials and bins** for pass/fail runs (A4 assumption), time-correlated noise for descriptive runs | noise level |
| Decoder | $W$ (2 × 16) | decoder sensitivity $w_j$ |
| **Controlled excitation** | For a calibration set $C$: $\bar\lambda_j$ (strong / weak / zero) and $s_j=\sigma_j^2/r$ | expression of $\bar u_j$ in calibrated directions; noise; $r$ |
| **Known drift** | Source $= (I+A^\ast)\times$ target, $A^\ast$ known; diagonal case: $A^\ast=\operatorname{diag}(\beta)$ in the $\bar U$ basis | $b_j=\beta_j$ |
| Drift types | **harmless** ($w_j = 0$ or $q_j = 0$), **harmful-if-mis-fitted** (weak excitation, high $c_j$), **necessary** (large $b_j$, well excited), **unrepresentable** (not linear in $z$) | methodology §Simulation study |
| Calibration draw | $r \in \{1,2,4,6\}$ trials per direction × $\lvert C\rvert \in \{2,4,8\}$ (decision 7); omitted test trials | budget grid |
| Fit | $A_0$ from the trajectory-means surrogate with ridge $\lambda_0'$ (closed form, §5.1) | $\lambda_0'$ |
| Outputs | simulated $\Delta^{(2)}_O(A_0)$; $R(A_0)$; predicted $\mathbb E\,\Delta^{(2)}_O$ from §5.4 per component | many seeds per cell |

### Gate A (approved 2026-12-15, with Wasif's changes)

| Check | Tests | Pass criterion |
|---|---|---|
| **A1 — Prop. 1** | Data term of the surrogate: $J_{\text{data}}(A+BP_{\mathcal N}) = J_{\text{data}}(A)$ for random $B$; prediction change $= WBP_{\mathcal N}z$ | equal to numerical precision (relative difference < 1e-10) |
| **A2 — Prop. 2** | As $\tau/(n\bar\lambda_{\min})\to 0$, $R(A)$ → mean squared blind-part prediction change $/(V_S+\epsilon)$ | gap shrinks monotonically; < 1e-3 relative at the smallest ratio |
| **A3 — harm where predicted** | Cells crossing excitation × decoder use | **harm:** mean $\Delta^{(2)}_O$ over seeds > 0 with a **95% CI excluding 0** in weak-excitation / high-decoder-use cells; **≈ 0:** 95% CI **includes 0** in zero-excitation or zero-decoder-use cells (definition of "zero excitation": see the open decision in §6) |
| **A4 — formula matches** | Simulated mean $\Delta^{(2)}_O$ vs the **fixed formula of §5.4**, across cells | **pass/fail only on diagonal cases** ($W^{\mathsf T}W$, $Q_O$ — and, as the derivation needs, $\bar V_C$, $A^\ast$ — diagonal in the $\bar U$ basis): Spearman ≥ 0.9 and slope 0.8–1.25. Non-diagonal cases: reported as a descriptive cross-term check |
| **A5 — the score works** | $R(A_0)$ separates harmful from harmless fits in simulation | AUROC ≥ 0.7 |
| **A6 — Prop. 4** | Two drifts differing only in $b_j$ on a weak direction: how distinguishable is the calibration evidence as $\bar\lambda_j \to 0$? | descriptive, not pass/fail |

**Gate A passes** if A1–A5 pass. The **MMD re-check** (do the surrogate's conclusions hold for $D(A)$?) runs
on the same simulator in the `adapters.py` step (decided 2026-12-15), not at Gate A.

### How $R$ is computed in the simulation (decided 2026-12-15)

$R$ is computed **exactly as it would be on real data**: nothing the simulator knows but the analyst would not is used.

| Ingredient | Computed from | Not from |
|---|---|---|
| $\hat S_C$, $\hat\lambda_j$, $\hat U$ (so $H_C$) | the **measured, noisy** calibration direction means $\hat m_{kt}$ | the true $\bar\lambda_j$ |
| $n$ | $r\lvert C\rvert$ | |
| $Q_O$ | simulated **source** trials of the omitted directions (30 per direction) | the true second moment |
| $V_S$ | the same source trials, $\operatorname{mean}\lVert Wz^S\rVert^2$ | |
| $\tau$ | one fixed value for all fits (a stand-in for a tuned value): $\tau=\sigma_{\mathrm{ref}}^2/T$ with $\sigma_{\mathrm{ref}}^2=0.08$, the middle of the simulated noise range | the true $\sigma_j$ of each fit |
| $\epsilon$ | $10^{-8}V_S$ | |

**Noise-corrected variant (descriptive only):** the same $R$ with $\hat\lambda_j$ replaced by
$\max(\hat\lambda_j-\hat s_j,0)$, where $\hat s_j=\hat u_j^{\mathsf T}\hat V_C\hat u_j/r$ and $\hat V_C$ is the pooled
within-direction covariance of the calibration trials (undefined for $r=1$: reported as missing). It is reported
next to the real-data $R$ (e.g. its AUROC in A5); whether `score.py` adopts it is decided later.

### Exact Gate A design (fixed before running)

All checks use $d=16$, $T=20$, 8 directions, 2 velocity components, fixed seeds. The fit is always the
closed-form surrogate $A_0$ of §5.1 with source means taken as exact (on real data they come from many source
trials). $\Delta^{(2)}_O$ is computed with the **population** second moment of the omitted target data
($Q_O^{\mathrm{tgt}}$, i.e. infinitely many test trials), so test-set noise, which is not part of Proposition 3,
does not blur the checks.

- **Diagonal system** (A1–A4, A6): pattern $j$ has time course $\varphi_j$ = the $j$-th cosine (DCT) basis vector
  over 20 bins, scaled to mean square 1. These are orthogonal, so $\bar S_C=\operatorname{diag}(\bar\lambda_j)$ holds
  exactly for any $C$. Calibrated directions express pattern $j$ with power $\bar\lambda_j$, omitted directions with
  power $p_j$. Trial noise is independent, with SD $\sigma_{jk}$ (pattern × direction). Drift $A^\ast=\operatorname{diag}(b)$.
- **A1:** patterns 12–15 fully absent from calibration (means and noise); $r=2$, $\lvert C\rvert=2$; 20 random $B$; $A\in\{A_0,$ a random $A\}$.
- **A2:** the same system, random $A$; $\tau/(n\hat\lambda_{\min})\in\{1,10^{-1},\dots,10^{-6}\}$ ($\hat\lambda_{\min}$ = smallest non-zero measured eigenvalue).
- **A3 (single test pattern):** pattern 0 is the test pattern, used by the omitted directions ($p_0=1$, test-trial
  noise SD 0.3) with no drift ($b_0=0$, the "harmful-if-mis-fitted" type). Patterns 1–7 are *read background*:
  read by the decoder, $\bar\lambda=1$, no noise, no drift, absent from the omitted directions. Patterns 8–15 are
  *unread background*: not read, $\bar\lambda=1$, noise SD 0.3, drift $b\sim U(-0.3,0.3)$, absent from the omitted
  directions. Cells: test pattern **weak** ($\bar\lambda_0=0.01$, noise SD 0.3) or **fully absent** ($\bar\lambda_0=0$,
  no calibration noise) × decoder **reads** it (weight 1) or **not** (weight 0), each at every budget $r\in\{1,2,4,6\}$,
  $\lvert C\rvert\in\{2,4\}$; $\lambda_0'=0.01$; 200 seeds; 95% CI = mean ± 1.96 SE. *Why the read background is
  noise-free:* the derivation (§5.4, term $q_j\sum_iw_i\mathcal V_{ij}$) shows that noise in **read** patterns
  carries a weak pattern's fitted noise into the decoder even when the decoder does not read the weak pattern
  itself. "Zero decoder use" can only give ≈ 0 when the read patterns are clean. Two cells are therefore
  reported **descriptively** with A4's formula, not under A3: *noise-only* ($\bar\lambda_0=0$, noise SD 0.3) and
  *zero use with noisy read patterns*. A3 passes if every weak × reads cell has a CI excluding 0 and every
  absent or not-read cell has a CI including 0.
- **A4:** 80 random cells (generator seed 2026): $\lvert C\rvert\in\{2,4\}$, $r\in\{1,2,4,6\}$, $\lambda_0'\in\{0.003,0.01,0.03\}$.
  Per pattern: $\bar\lambda_j$ strong (prob. 0.5, log-uniform 0.1–1), weak (0.35, log-uniform 0.001–0.03) or
  noise-only (0.15, 0); $\sigma_j^2$ log-uniform 0.01–0.2; $b_j\sim U(-0.4,0.4)$; $p_j$ log-uniform 0.01–1. Decoder
  reads 2 random patterns, one per velocity component, weights $\sim U(0.5,2)$ (so $W^{\mathsf T}W$ is diagonal).
  300 seeds per cell. **Slope** = least-squares slope through the origin of simulated on predicted (the formula
  has no intercept). Descriptive extras: a general $W$; time-correlated noise (AR(1), 0.5 per bin); the tuned
  (non-diagonal) system, with the formula evaluated in the $\bar U$ basis.
- **A5 (tuned system, realistic):** 1000 fits. Each fit draws a new system: pattern 0 condition-independent;
  patterns 1–15 with cosine tuning of harmonic 1–3 and random phase; separable smooth time courses (Gaussian
  bumps); amplitude $0.8^j$; noise $\sigma_j^2\sim U(0.02,0.15)$; drift $A^\ast=s\,G/\sqrt d$ ($G$ Gaussian, $s\sim U(0.05,0.5)$);
  decoder $W$ Gaussian, column $j$ scaled by $0.8^j$. Calibration: arrangement adjacent-2, opposite-2, adjacent-4 or
  spread-4 with a random rotation (8 directions has no omitted set); $r\in\{1,2,4,6\}$; $\lambda_0'\in\{0.003,0.01,0.03\}\times$
  mean signal power. Label harmful $=\Delta^{(2)}_O(A_0)>0$. **AUROC of the real-data $R(A_0)$**; descriptive: the
  noise-corrected $R$, $\tau\times\{0.1,10\}$, and two simple predictors (update size $\lVert A_0\rVert_F$; omitted change
  without support weighting, i.e. $H_C=I$).
- **A6:** pattern 0 weak with omitted use; the two drifts $b_0=\pm0.3$ have the same source means. Over
  $\bar\lambda_0\in[10^{-4},1]$: AUROC of the optimal (likelihood-ratio) test between the two drifts from the
  calibration means (simulated and exact, $\Phi(d'/\sqrt2)$), and the omitted harm of "accept $A_0$" vs "restrict
  (no update)" under each drift.

---

## 4. What looked unclear or wrong in v5 — status

| # | Issue | Status |
|---|---|---|
| 1 | With the ridge term, the exact blind part of $A_0$ is zero, so $R(A_0)\to 0$ in the Proposition-2 limit; Propositions 1–2 describe other updates, and harm for $A_0$ comes from weakly excited directions | Stands. A1 tests the **data term** only; A3/A4 test weak excitation |
| 2 | Exact null spaces do not occur in the real data ($d = 16$, $T = 20$: even 2 directions give 40 points; trial noise is full rank) | Stands; Proposition 3 is the one that matters on real data |
| 3 | $v_j$ seemed to miss the ridge factor | **Resolved by derivation (§5.3):** $v_j$ carries $\bar\lambda_j/(\bar\lambda_j+s_j+\lambda_0')^2$ and a noise-on-noise term |
| 4 | $n$ in $H_C$: total or per direction? | **Decided: total** $n = r\lvert C\rvert$. Version 1 of this note suggested per direction; the derivation (§5.6) shows Wasif was right |
| 5 | $Q_O$ not defined exactly | **Decided:** uncentred second moment over all trials and bins of the omitted source directions |
| 6 | $b_j$, $c_j$ written as scalars although the update is a matrix | **Resolved for the diagonal case (§5.4):** $b_j=\beta_j$, $c_j=w_jq_j$; non-diagonal cases give cross-terms, reported descriptively (A4) |
| 7 | Undefined constants $\lambda_0'$, $\epsilon$, $\epsilon_w$ | $\lambda_0'$ defined (§5.1); $\epsilon$, $\epsilon_w$ still need values |
| 8 | MMD cannot be checked at Gate A in the current order | **Decided:** MMD re-check in the `adapters.py` step (CLAUDE.md updated) |
| 9 | Small points: Prop. 2 limit divided by $V_S+\epsilon$; uncentred $\bar S_C$ includes the shared time course; use $\Delta^{(2)}_O$ for theory checks; $S_C=\bar S_C+\bar V_C$ needs balanced trials | Stand |
| **10** | **New (§5.2): v5 says the fit adds *zero-mean* noise. For the surrogate it does not:** noise in the calibration means biases the fit towards shrinking (errors-in-variables). This adds a term $\kappa_j$ that depends on trials per direction $r$, not on $n$ | New finding; included in the fixed formula |
| **11** | **New (§5.5): "completely unexcited components contribute nothing" holds only if the pattern is absent from the calibration data in both the means and the trial noise ($\bar\lambda_j = 0$ and $s_j = 0$).** A pattern with noise but no mean signal is still fitted (to noise) and can cause harm | New finding; affects the A3 definition (§6) |

---

## 5. Derivation of Proposition 3 for the trajectory-means surrogate (diagonal case)

### 5.1 Model and fit

Work in the coordinates of the orthonormal directions $\bar u_1,\dots,\bar u_d$. "Diagonal case" means that
$\bar S_C$, $\bar V_C$, $W^{\mathsf T}W$, $Q_O^{\mathrm{tgt}}$ and $A^\ast$ are all diagonal in this basis.

- **Calibration points.** $\lvert C\rvert$ directions × $T$ bins give $N=\lvert C\rvert T$ points $p$. The true
  (noise-free) target means $m_p\in\mathbb R^d$ satisfy $\frac1N\sum_p m_{i,p}m_{j,p}=\bar\lambda_j\,\delta_{ij}$.
- **Noise.** $r$ trials per direction; trial noise along $\bar u_j$ has variance $\sigma_j^2$, independent across
  trials, bins and components (A4), Gaussian. The calibration mean is $\hat m_p=m_p+\bar e_p$ with
  $\operatorname{Var}(\bar e_{j,p})=s_j=\sigma_j^2/r$.
- **Drift (exactly representable).** Source $=(I+A^\ast)\times$ target, $A^\ast=\operatorname{diag}(\beta_1,\dots,\beta_d)$,
  so the source means are $m^S_p=(I+A^\ast)m_p$, and $b_j:=\beta_j$.
- **Surrogate fit** (defines $\lambda_0'$):

$$J(A)=\frac1N\sum_p\big\lVert(I+A)\hat m_p-m^S_p\big\rVert^2+\lambda_0'\lVert A\rVert_F^2
\;\Rightarrow\;
A_0=(\hat C-\hat S)(\hat S+\lambda_0'I)^{-1},$$

$$\hat S=\frac1N\sum_p\hat m_p\hat m_p^{\mathsf T},\qquad \hat C=\frac1N\sum_p m^S_p\hat m_p^{\mathsf T}.$$

  (Set the gradient $2[(I+A)\hat S-\hat C]+2\lambda_0'A$ to zero.)

### 5.2 Mean of the fitted update: kept fraction and a systematic shrink

Write $\hat C-\hat S=\frac1N\sum_p\big[A^\ast m_p-\bar e_p\big]\hat m_p^{\mathsf T}$ (because $m^S_p-\hat m_p=A^\ast m_p-\bar e_p$). Taking expectations,

$$\mathbb E[\hat S]=\operatorname{diag}(\bar\lambda_j+s_j),\qquad \mathbb E[\hat C-\hat S]=\operatorname{diag}(\beta_j\bar\lambda_j-s_j).$$

To first order (fluctuations of the inverse neglected), the fitted update is diagonal on average with

$$\boxed{\;\mu_j=\mathbb E[A_0]_{jj}\approx\frac{\beta_j\bar\lambda_j-s_j}{D_j}=\rho_j\beta_j-\kappa_j,\qquad
D_j=\bar\lambda_j+s_j+\lambda_0',\quad \rho_j=\frac{\bar\lambda_j}{D_j},\quad \kappa_j=\frac{s_j}{D_j}\;}$$

- $\rho_j$ is v5's kept fraction, but with the **noise $s_j$ in the denominator** (v5: $\bar\lambda_j/(\bar\lambda_j+\lambda_0')$).
- $-\kappa_j$ is **new**: a systematic shrink. Fitting clean source means on *noisy* calibration means makes the
  fit scale noisy patterns down (the classic errors-in-variables attenuation). It is not zero-mean noise. It
  depends on $s_j=\sigma_j^2/r$, i.e. on **trials per direction**, not on the total.

### 5.3 Spread of the fitted update: $v_j$ with the ridge factor

Let $a_{ij}=\frac1N\sum_p m_{i,p}\bar e_{j,p}$ and $\tilde e_{ij}=\frac1N\sum_p\bar e_{i,p}\bar e_{j,p}-\delta_{ij}s_i$. A
first-order expansion of $A_0$ around its mean gives

$$D_j\,\delta A_{ij}=(\beta_i-\mu_i)\,a_{ij}-(1+\mu_i)\,a_{ji}-(1+\mu_i)\,\tilde e_{ij}.$$

With Gaussian noise: $\operatorname{Var}a_{ij}=s_j\bar\lambda_i/N$; $\operatorname{Var}\tilde e_{ij}=s_is_j/N$ ($i\ne j$) and $2s_j^2/N$ ($i=j$);
$a_{ij}$, $a_{ji}$ ($i\neq j$) and $\tilde e_{ij}$ are uncorrelated. Hence

$$\operatorname{Var}[A_0]_{jj}\approx\frac{(\beta_j-1-2\mu_j)^2\,s_j\bar\lambda_j+2(1+\mu_j)^2s_j^2}{N\,D_j^2},$$

$$\operatorname{Var}[A_0]_{ij}\approx\frac{(\beta_i-\mu_i)^2s_j\bar\lambda_i+(1+\mu_i)^2s_i\bar\lambda_j+(1+\mu_i)^2s_is_j}{N\,D_j^2}\quad(i\neq j).$$

Call these $\mathcal V_{ij}$. The **ridge factor** is visible: the leading part of $\mathcal V_{jj}$ is
$\dfrac{\bar\lambda_j}{(\bar\lambda_j+s_j+\lambda_0')^2}\cdot\dfrac{s_j(\beta_j-1-2\mu_j)^2}{N}$, which goes to zero as $\bar\lambda_j\to 0$ —
the property v5's text needed. The extra $s^2$ terms are noise fitted to noise.

### 5.4 Expected harm — the fixed formula for check A4

For an omitted target test sample $z$, the error with adapter $A$ is $W(A-A^\ast)z$ (velocity noise cancels
in the difference). With $w_i=\bar u_i^{\mathsf T}W^{\mathsf T}W\bar u_i$ and $q_j=\bar u_j^{\mathsf T}Q_O^{\mathrm{tgt}}\bar u_j$ (diagonal case),

$$\Delta^{(2)}_O(A)=\sum_{i,j}w_i\,q_j\Big[(A-A^\ast)_{ij}^2-(A^\ast_{ij})^2\Big],$$

and taking the expectation over calibration noise,

$$\boxed{\;\mathbb E\,\Delta^{(2)}_O(A_0)\approx\sum_j c_j\Big[\,v_j-\rho_j(2-\rho_j)\,b_j^2+2(1-\rho_j)\,b_j\kappa_j+\kappa_j^2\,\Big],\qquad
c_j=w_jq_j,\quad v_j=\sum_i\frac{w_i}{w_j}\,\mathcal V_{ij}\;}$$

(for $w_j=0$ write the $j$ term as $q_j\sum_i w_i\mathcal V_{ij}$). With $\kappa_j=0$ this is exactly v5's
eq:decomp; the two new terms come from the systematic shrink of §5.2. **This formula is fixed; check A4
compares the simulated mean $\Delta^{(2)}_O$ against it.**

### 5.5 What it says, in words

- **Gain:** a needed correction $b_j$ is recovered in proportion $\rho_j$; well-excited patterns ($\bar\lambda_j\gg s_j,\lambda_0'$) get almost all of it.
- **Cost:** noise $v_j$ (shrinks with more total trials) and the shrink $\kappa_j$ (shrinks only with more trials *per direction*).
- **Harm** = cost > gain, weighted by $c_j$ (decoder sensitivity × omitted use).
- **Zero excitation.** If the pattern is absent from the calibration data in both mean and noise ($\bar\lambda_j=s_j=0$), then $\rho_j=\kappa_j=\mathcal V_{\cdot j}=0$: no contribution (v5's statement holds). If it is present only as noise ($\bar\lambda_j=0$, $s_j>0$), the fit still shrinks it ($\kappa_j=s_j/(s_j+\lambda_0')$) and adds noise, so it **can harm** omitted movements that use it.
- **Approximation.** First order in $1/N$, inverse-matrix fluctuations neglected; most accurate for large $N$ and small $s_j$. Time-correlated noise reduces the effective $N$, which is why pass/fail runs use independent noise.

### 5.6 The $n$ question (total vs per direction)

**Answer: total, $n=r\lvert C\rvert$ — Wasif's reasoning is right.** From §5.3 (with small $\lambda_0'$ and $s_j\ll\bar\lambda_j$),
the precision with which calibration determines the update along $\bar u_j$ is

$$\frac{1}{\operatorname{Var}[A_0]_{jj}}\;\approx\;\frac{N\bar\lambda_j}{s_j}\;=\;\frac{\lvert C\rvert T\,\bar\lambda_j}{\sigma_j^2/r}\;=\;T\cdot\underbrace{r\lvert C\rvert}_{n}\cdot\frac{\bar\lambda_j}{\sigma_j^2}.$$

Because $\bar\lambda_j$ is an average over the calibrated directions (the $1/\lvert C\rvert$ in eq:sbar), the
information is "total trials × averaged excitation":

| Pattern | $\bar\lambda_j$ as $\lvert C\rvert$ grows | Information $n\bar\lambda_j$ | Correct? |
|---|---|---|---|
| Shared by all calibrated directions | stays the same | grows with $\lvert C\rvert$ (more trials see it) | yes |
| Expressed by only one calibrated direction (strength $\lambda$) | $\lambda/\lvert C\rvert$ | $r\lvert C\rvert\cdot\lambda/\lvert C\rvert=r\lambda$, independent of $\lvert C\rvert$ (only that direction's trials see it) | yes |

With $n=r$ (my version-1 suggestion), the first row would wrongly get no credit for extra directions. Three caveats:

1. The **shrink $\kappa_j$ depends on $r$ only**, and $H_C$ does not contain it; adding directions does not
   remove the bias of noisy per-direction means.
2. $\tau$ plays the role of $\sigma_j^2/T$ and is the **same for every component**; if trial noise differs a lot
   between components, a component-specific $\tau_j\propto\bar u_j^{\mathsf T}\bar V_C\bar u_j$ would match the
   derivation better (not proposed now; noted for `score.py`).
3. $H_C$ is computed from the empirical $\bar S_C$, whose eigenvalues are inflated by noise
   ($\mathbb E\hat\lambda_j=\bar\lambda_j+s_j$), so a noise-only pattern looks slightly excited.

---

## 6. Decisions

**Made by Wasif on 2026-12-15 (on version 1):**

1. Gate A checks A1–A6 approved, with: A3 defined by 95% CIs (harm: CI excludes 0; ≈ 0: CI includes 0);
   A4 pass/fail only on diagonal cases, non-diagonal reported as a cross-term check; A4 compares against a
   formula fixed in this note before any simulation (§5.4); A1, A2, A5 (AUROC ≥ 0.7), A6 as proposed.
2. $n$ in $H_C$ = total calibration trials $r\lvert C\rvert$ (confirmed by §5.6).
3. $Q_O$ = uncentred second moment of source patterns over all trials and time bins of the omitted directions.
4. MMD re-check moves into the `adapters.py` step.

**Made by Wasif on 2026-12-15 (on version 2):**

5. A3 zero-excitation cells = pattern **fully absent** from calibration ($\bar\lambda_j=0$, $s_j=0$); noise-only
   ($\bar\lambda_j=0$, $s_j>0$) is its own cell, judged under A4 / descriptively.
6. $\epsilon=\epsilon_w=10^{-8}V_S$. *Note for `score.py`:* $\epsilon_w$ is added to $\lVert f(x)\rVert^2$ in $R_{\mathrm{MA}}$
   (pattern units), so $10^{-8}V_S$ mixes units; harmless at this size, but revisit when $R_{\mathrm{MA}}$ is built.
   **Fixed 2026-12-19 (`score.py`):** $\epsilon=10^{-8}V_S$ (velocity units, unchanged) and
   $\epsilon_w=10^{-8}\cdot\frac{1}{\lvert\mathcal P_O\rvert}\sum_{x\in\mathcal P_O}\lVert f(x)\rVert^2$ (pattern units), so each constant
   has the units of the quantity it is added to.
   Not used at Gate A.
7. Wherever $R$ is evaluated (A2, A5, ...), it is computed as on real data: $H_C$ from the measured, noisy
   calibration means ($\hat\lambda_j$), not the true $\bar\lambda_j$. A noise-corrected variant
   ($\max(\hat\lambda_j-\hat s_j,0)$) is reported descriptively only (§3).


## 7. Method-agnostic score (copied verbatim from Methodology v5, `main.tex` lines 388–394; added 2026-12-19)

\subsection{Method-agnostic score}
To check other alignment methods, a related score compares the original and updated predictions on source examples $\mathcal P_O$ of omitted movements, weighting each example by how weakly calibration supports it:
\begin{equation}
 R_{\mathrm{MA}}=\frac{1}{\lvert\mathcal P_O\rvert(V_S+\epsilon)}\sum_{x\in\mathcal P_O}\frac{f(x)^{\mathsf T}H_Cf(x)}{\lVert f(x)\rVert^2+\epsilon_w}\,\big\lVert\hat y_{\mathrm{new}}(x)-\hat y_{\mathrm{old}}(x)\big\rVert^2 .
 \label{eq:ma}
\end{equation}
Here $\epsilon_w$ is another small constant. The score uses calibration activity (through $H_C$), the source examples and the two sets of predictions, but not the method's internal parameters, so it can score factor-analysis stabilisation and Cycle-GAN. It is validated empirically.

**Definitions (same file):** $f(x)$ = the $d$ shared patterns from the source-fitted PCA (here the adapter's top 16
PCs); $\mathcal P_O$ = individual source examples (time bins) of the omitted movements; $V_S$ = mean squared source
velocity; $\hat y_{\mathrm{old}}$ = prediction with no adaptation, $\hat y_{\mathrm{new}}$ = prediction after the adapter;
$H_C$ = weak-support weights (eq:support). **$H_C$ is exactly the one $R(A)$ uses at Gate A** (§3, "How $R$ is
computed"): $\hat U\operatorname{diag}\big(\tau/(n\hat\lambda_j+\tau)\big)\hat U^{\mathsf T}$ from the measured calibration means, $n=r\lvert C\rvert$
total calibration trials, $\tau=\sigma^2_{\mathrm{ref}}/T$. It contains no $\kappa$ term (κ appears only in the expected-harm
formula of §5.4; see §5.6 point 1). $\epsilon$, $\epsilon_w$: decision 6 (fixed 2026-12-19).
