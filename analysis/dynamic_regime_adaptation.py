#!/usr/bin/env python3
"""Causal robust session adaptation primitives. Research only.

All updates are sequential: callers must update only after an observation is
available. No future/full-session statistics are computed here.
"""
from collections import deque
from math import isfinite
from statistics import median

EPS = 1e-9

def quantile(values, q):
    if not values:
        return None
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    p = max(0.0, min(1.0, q)) * (len(xs) - 1)
    lo = int(p); hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (p - lo)

class CausalRobustNormalizer:
    """Rolling median/MAD with shrinkage toward fixed training priors."""
    def __init__(self, priors=None, window=200, min_local=20, shrink_n=40):
        self.priors = priors or {}
        self.window = max(5, int(window))
        self.min_local = max(3, int(min_local))
        self.shrink_n = max(1, int(shrink_n))
        self.values = {}

    def update(self, name, value):
        value = float(value)
        if not isfinite(value):
            return
        self.values.setdefault(name, deque(maxlen=self.window)).append(value)

    def baseline(self, name):
        prior = self.priors.get(name, {})
        prior_loc = float(prior.get("median", 0.0))
        prior_scale = max(EPS, float(prior.get("scale", 1.0)))
        xs = list(self.values.get(name, ()))
        n = len(xs)
        if n < self.min_local:
            return {"median": prior_loc, "scale": prior_scale,
                    "local_n": n, "local_weight": 0.0}
        local_loc = median(xs)
        local_scale = max(EPS, 1.4826 * median([abs(x-local_loc) for x in xs]))
        # Reliability-weighted shrinkage; local estimates dominate gradually.
        w = n / (n + self.shrink_n)
        loc = (1-w)*prior_loc + w*local_loc
        # Geometric blend avoids a negative/unstable scale.
        scale = prior_scale ** (1-w) * local_scale ** w
        return {"median": loc, "scale": max(EPS, scale),
                "local_n": n, "local_weight": w}

    def transform(self, name, value, clip=4.0):
        b = self.baseline(name)
        z = (float(value)-b["median"]) / b["scale"]
        return max(-clip, min(clip, z))

    def snapshot(self):
        names = sorted(set(self.priors) | set(self.values))
        return {name: self.baseline(name) for name in names}

class RegimeGate:
    """Interpretable probabilistic gate with an explicit unknown regime.

    Scores are supplied by expert feature functions. Softmax is implemented
    locally so this module has no third-party runtime dependency.
    """
    def __init__(self, temperature=1.0, unknown_below=0.45, entropy_limit=1.45):
        self.temperature = max(EPS, float(temperature))
        self.unknown_below = float(unknown_below)
        self.entropy_limit = float(entropy_limit)

    def predict(self, logits):
        if not logits:
            return {"probabilities": {}, "state": "unknown", "entropy": 0.0}
        m = max(float(v) for v in logits.values())
        exps = {k: __import__("math").exp((float(v)-m)/self.temperature)
                for k,v in logits.items()}
        total = sum(exps.values())
        probs = {k:v/total for k,v in exps.items()}
        entropy = -sum(p*__import__("math").log(max(EPS,p)) for p in probs.values())
        state, confidence = max(probs.items(), key=lambda kv:kv[1])
        if confidence < self.unknown_below or entropy > self.entropy_limit:
            state = "unknown"
        return {"probabilities": probs, "state": state,
                "confidence": confidence, "entropy": entropy}

def mixture_utility(regime_probabilities, expert_estimates, uncertainty_penalty=1.0):
    """Conservative mixture utility; missing experts contribute no positive edge.

    expert_estimates[k] = {"mean": expected net utility, "sd": uncertainty}
    """
    mean = 0.0
    for regime, prob in regime_probabilities.items():
        est = expert_estimates.get(regime)
        if est is not None:
            mean += float(prob) * float(est["mean"])
    variance = 0.0
    for regime, prob in regime_probabilities.items():
        est = expert_estimates.get(regime)
        if est is None:
            variance += float(prob) * (1.0 + mean*mean)
            continue
        mu = float(est["mean"]); sd = max(0.0, float(est["sd"]))
        variance += float(prob) * (sd*sd + (mu-mean)*(mu-mean))
    uncertainty = variance ** 0.5
    return {"mean": mean, "uncertainty": uncertainty,
            "lower_confidence_utility": mean-uncertainty_penalty*uncertainty}

def shrinkage_threshold(global_threshold, session_quantile, sample_count,
                        reliability=1.0, shrink_n=40):
    """Shrink session quantile toward global prior when evidence is sparse."""
    n = max(0, int(sample_count))
    w = (n/(n+max(1,int(shrink_n)))) * max(0.0,min(1.0,float(reliability)))
    return (1-w)*float(global_threshold) + w*float(session_quantile)

