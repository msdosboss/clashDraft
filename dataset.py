import torch
from torch.utils.data import Dataset, DataLoader
from api import MatchEntry
from api import createChampionIds
import random
import polars

class MatchDataset(Dataset):
    def __init__(self, matchesDF: polars.DataFrame, isTrain: bool = True, fixedK: int = 0):
        champDict = createChampionIds()
        self.emptyId = champDict[-1].embeddingId
        self.isTrain = isTrain
        self.fixedK = fixedK
        self.blueIds = list()
        self.redIds = list()
        self.bWin = list()

        role_cols = [
            "bTopId", "bJgId", "bMidId", "bBotId", "bSupId",
            "rTopId", "rJgId", "rMidId", "rBotId", "rSupId",
        ]
        #Remove non complete entries
        matchesDF = matchesDF.filter(
            polars.all_horizontal(
                (polars.col(c) >= 0) & (polars.col(c) <= self.emptyId) for c in role_cols
            )
        )

        blue = torch.tensor(
            matchesDF.select(["bTopId", "bJgId", "bMidId", "bBotId", "bSupId"]).to_numpy(),
            dtype=torch.long
        )
        red = torch.tensor(
            matchesDF.select(["rTopId", "rJgId", "rMidId", "rBotId", "rSupId"]).to_numpy(),
            dtype=torch.long
        )
        win = torch.tensor(matchesDF["bWin"].to_numpy(), dtype=torch.float32)

        if(isTrain):
            #side swap, 2x training data
            self.blueIds = torch.cat([blue, red], dim=0)
            self.redIds = torch.cat([red, blue], dim=0)
            self.bWin = torch.cat([win, 1.0 - win], dim=0)

        else:
            #Dont dup validation/test rows
            self.blueIds = blue
            self.redIds = red
            self.bWin = win


    def __len__(self):
        return len(self.bWin)

    def __getitem__(self, idx: int):
        k = self.fixedK
        blueId = self.blueIds[idx].clone()
        redId = self.redIds[idx].clone()
        bWin = self.bWin[idx]

        if self.isTrain:
            k = 0 if random.random() < 0.3 else random.randint(1,9)

        emptyIndices = random.sample(range(10), k)
        
        for index in emptyIndices:
            if(index < 5):
                blueId[index] = self.emptyId
            else:
                redId[index - 5] = self.emptyId

        return blueId, redId, bWin

