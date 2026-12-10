# Round 3 rules: final design and confirmation campaign
(written before any Round 3 run; see rules_written_at.txt)

The researcher adopted the 60 mm free stroke as the final design after the exploratory Stage 4 of
Round 2. Round 3 confirms the design on road realizations that have never been used.

RV12 Final design. The free stroke smax of the isolation stage and the range of the stage-travel
     sensor are 60 mm (bump stops at +-60 mm) instead of 40 mm. Everything else is the Round 2 design:
     unilateral fruit support, contact stiffness 1.6e6 N/m, stage natural frequency 2.5 Hz at 50 %
     payload, the control laws, fruit observer, soft guard and supervisor of rules RV1-RV3 and RV11.
RV13 Tuning. Cases B, C and D keep the settings selected under rules RV4 and RV5 with the 60 mm stroke
     in Stage 4 (zeta_B = 0.5; zeta_C = zeta_D = 0.5, alpha = 0). The Case E schedule keeps the Stage 4
     values of the six loose-fill classes and is completed for the other twelve fragility classes
     (no cushioning, formed liner) by rule RV5 under the same training conditions (Latin square,
     training seeds 1 and 2): step 1 (zeta, alpha) with the guard off, step 2 guard multiplier k, with
     the Case D peak-acceleration references of all 18 classes re-run at 60 mm. The tuning runs of
     Stage 4 are reused, not repeated. No evaluation seed is used for tuning.
RV14 Seeds. Round 3 uses seeds that no earlier stage has used: 3001-3005 for Stages 2, 3b and 3c
     (and the guard ablation); 3001-3003 for Stages 3d and 3e; 6001 + i for Monte Carlo sample i;
     3001 for the solver cross-check; 301-310 for the contact-stiffness check. The Stage 4 evaluation
     runs (seeds 2001-2002) are not pooled with Round 3.
RV15 Evaluation. Stage 2 with the guard ablation of rule RV8, Stages 3a-3e and the solver cross-check
     are repeated exactly as in Round 2. Stage 1 is not repeated (fs is fixed by RV12); the contact-
     stiffness check of rule DR1 is repeated as a verification only, and the contact stiffness stays at
     1.6e6 N/m. The engineering targets T1-T7 are judged on Round 3 with the acceptance rules of
     Table 15 and rules DR8-DR13 unchanged (T2 as in RV10; T7 by the timing budget). The results are
     reported whatever they are; Rounds 1 and 2 and Stage 4 are reported as design iterations.
