import torch
from api import createChampionIds

if __name__ == "__main__":
    champDict = createChampionIds()
    champEmbed = torch.nn.Embedding(len(champDict), 24)
