# Numerical definitions

For age j in weekly periods use weights proportional to 2^(-j/h). Divide weighted central second moments by 1 - sum(w²). Effective sample size is 1/sum(w²). The optional hybrid mixes half full-history and half recent-window weight. Eligibility requires feature release by each origin and label maturity strictly before the cutoff. Embargo removes the last eligible labels. All timestamps require timezones.

Use QLIKE = log(v) + e²/v with positive weekly variance v and common equal-basket innovation e relative to the preceding window mean. Lower loss wins. Compare the reduction using 4,000 paired circular resamples at four-week block length, seed 20261230. Use a one-sided 5% family budget divided by four for the lower bound. Multiply the centred bootstrap tail probability by four and cap at one. This is diagnostic inference on reused history.

For independent normal observations, precision adds n / noise variance to prior precision. Reject overlapping dates. For observed transitions, add integer counts to positive Dirichlet pseudo-counts and normalise rows. Latent smoothed transitions are excluded. The bounded L2 update solves a squared-error proxy then interpolates only compatible coordinates. It does not enforce coupled portfolio constraints.
