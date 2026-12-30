# Regime compass

The forecast must match the published market session. The response must have a nonempty array of unique regime names matching the number of finite probabilities in [0,1]. Their sum must be within 0.000001 of one. Portfolio activation must be explicitly false. Invalid responses keep the distribution hidden. If the publication advances during retrieval, request the new session after the outstanding request finishes.

Read the horizon, freshness, input coverage and largest probability in the existing macro strip. Expand the compass to inspect all states. Each meter carries the original probability. Text is rounded to two decimal percentage points. The state probabilities cannot be interpreted as a recession forecast or proposed portfolio weights.

## Economic time machine

The daily monitor supplies UNRATE, CPIAUCSL, INDPRO, DGS10 and DGS3MO. Each historical readout checks availability against the session cutoff and observation date. The release filter excludes unavailable and stale values. Differences are in the units of the underlying series and refer to the prior distinct release within the quarter. Carry-forward observations do not constitute independent releases. The yield curve uses the backend value, which requires matching observation dates. This feature estimates neither causal effects nor recession risk.
