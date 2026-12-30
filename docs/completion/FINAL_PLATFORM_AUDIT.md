# Investment economics review

See [baseline](BASELINE_AUDIT.md) and [implementation manifest](IMPLEMENTATION_CHECKLIST.json). Static inventory covers the tracked project. Manual review was concentrated on weekly decision timing, portfolio economics, preview reporting and approval boundaries. The full model inventory has not received independent line-by-line validation.

The December 24 control report is reproducible at the stored precision. The live preview reflects a December 29 observation. Source equality was verified by the Chromium harness. The long-term refit has 46.35% cash and zero equities. Its annual model volatility of 0.62% is distinct from historical realised risk. The historical account illustration lacks actual funding evidence.

The implied zero prior, the second uncertainty discount and a positive cash hurdle explain part of the observed convergence. The code does not establish that the solver is broken, that cash always earns zero, that the turnover regulariser equals a paid fee or that a higher equity minimum improves performance. The latest refit cannot be backdated into the replay.

The installed image remains separate from the loopback preview. The release evidence under var/integrated-deployment/e08de8e predates these local changes. No clearance is inferred for the modified tree.
