import torch
from torch import nn


class DenoisingAutoencoder(nn.Module):
    def __init__(self):
        super().__init__()
        layers = []
        for incoming, outgoing, groups in [(1, 16, 4), (16, 32, 8), (32, 64, 8)]:
            layers += [nn.Conv2d(incoming, outgoing, 3, 2, 1), nn.GroupNorm(groups, outgoing), nn.ReLU()]
        layers += [nn.Conv2d(64, 16, 3, 1, 1), nn.GroupNorm(4, 16), nn.ReLU()]
        for incoming, outgoing, groups in [(16, 32, 8), (32, 16, 4), (16, 8, 4)]:
            layers += [
                nn.ConvTranspose2d(incoming, outgoing, 4, 2, 1),
                nn.GroupNorm(groups, outgoing),
                nn.ReLU(),
            ]
        layers += [nn.Conv2d(8, 1, 3, 1, 1), nn.Softplus()]
        self.network = nn.Sequential(*layers)

    def forward(self, log_magnitude_tensor):
        return self.network(log_magnitude_tensor)[..., :257, :257]


def masked_magnitude_loss(prediction, target, mask):
    return ((prediction - target[..., :257, :257]).abs() * mask).sum() / mask.sum().clamp_min(1)


def adam_for(model, config):
    return torch.optim.Adam(
        model.parameters(),
        lr=config.learning_rate,
        betas=(0.9, 0.999),
        eps=1e-8,
        weight_decay=config.weight_decay,
    )
