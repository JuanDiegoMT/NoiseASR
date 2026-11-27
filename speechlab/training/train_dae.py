from speechlab.models.dae import DenoisingAutoencoder, masked_magnitude_loss
from speechlab.training.common import train


def loss(model, batch):
    noisy, target, mask = batch
    return masked_magnitude_loss(model(noisy), target, mask)


if __name__ == "__main__":
    train("dae", lambda _: DenoisingAutoencoder(), loss)
