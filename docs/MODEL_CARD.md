# Model card — implementation, no published trained release

Intended use: a local university research comparison on English read speech and sequential synthetic conversations. Not identity recognition, medical use, surveillance or production meeting transcription.

DAE: true bottleneck convolutional encoder/decoder from the specification, log1p magnitude, masked L1, 512-point STFT/128 hop, noisy phase, Adam (lr .001, betas .9/.999, eps 1e-8, weight decay 0), 40 initial epochs, patience 7. Training-only dynamic SNR [-5,25] dB and 10% clean examples. No skip connections. Inference chunks 2.048 seconds, half overlap; positive weights and exact duration.

Speaker: 40-mel features, per-window masked normalization, TDNN 128/128/256, masked mean/std, 128-dimensional unit vector, training-only classifier. Adam (lr .001, weight decay .0001), 30 initial epochs, patience 5. Validation is on unseen-speaker same/different cosine trials, not unknown classes through the training head. Average cosine agglomeration threshold starts .35 and needs dev tuning.

ASR: Kaldi monophone → alignment → delta triphone, diagonal GMM/HMM, 13 MFCCs, mean CMVN with variance normalization false, order-2 deltas (39 dimensions). Lexicon and pruned trigram from SLR11. Training uses maximum-likelihood sufficient statistics/forced alignment; it does not use Adam. Source pin, tree, graph, symbols, phones, lexicon, feature/decode settings and dataset hashes belong in every actual bundle.

No model weights or corpus training metrics are shipped in Git. Check artifact metadata and validate on held-out speech before claiming readiness. Unit-test training on generated tensors proves executable gradients, not speech quality. Confidence remains null until a calibrated method is actually implemented. Model readiness is independent by component; a missing component returns a typed error.

Limitations: small read-speech corpora, vocabulary/OOV restrictions, domain shift, noisy phase, approximate turn boundaries, uncalibrated clustering and unsupported substantial overlap. Anonymous labels are local to a recording and do not identify people. Hyperparameters are configurable starting choices, not measured optima. Keep negative results.
