import numpy as np
from scipy.special import logsumexp


def diagonal_gmm_loglikelihood(observations, weights, means, variances):
    weights, means, variances = map(np.asarray, (weights, means, variances))
    if np.any(weights <= 0) or not np.isclose(weights.sum(), 1) or np.any(variances <= 0):
        raise ValueError("Normalized positive weights and variances required")
    x = np.asarray(observations)[:, None, :]
    component = -0.5 * (np.log(2 * np.pi * variances).sum(-1) + ((x - means) ** 2 / variances).sum(-1))
    return logsumexp(component + np.log(weights), axis=1)
