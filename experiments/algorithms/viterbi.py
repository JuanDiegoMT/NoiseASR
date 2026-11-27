import numpy as np


def viterbi(log_initial, log_transition, log_emission):
    emission = np.asarray(log_emission)
    score = np.asarray(log_initial) + emission[0]
    backs = []
    for frame in emission[1:]:
        candidates = score[:, None] + log_transition
        back = candidates.argmax(axis=0)
        score = candidates[back, np.arange(len(score))] + frame
        backs.append(back)
    last = int(score.argmax())
    path, best = [last], float(score[last])
    for back in reversed(backs):
        path.append(int(back[path[-1]]))
    return list(reversed(path)), best
