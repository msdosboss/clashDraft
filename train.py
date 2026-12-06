import torch
import polars
from model import DraftValueNet
from dataset import MatchDataset
from api import createChampionIds
from torch.utils.data import Dataset, DataLoader

def openMatches(fileName: str):
    matchDF = polars.read_parquet(fileName)
    champDict = createChampionIds()
    emptyId = champDict[-1].embeddingId
    role_cols = [
        "bTopId", "bJgId", "bMidId", "bBotId", "bSupId",
        "rTopId", "rJgId", "rMidId", "rBotId", "rSupId",
    ]

    # Drop any row with an unassigned role (-1) or out-of-bounds ID
    matchDF = matchDF.filter(
        polars.all_horizontal(
            (polars.col(c) >= 0) & (polars.col(c) <= emptyId) for c in role_cols
        )
    )
    return matchDF

if __name__ == "__main__":
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    epochs = 15
    champDict = createChampionIds()
    matchDF = openMatches("matches.parquet")
    criterion = torch.nn.BCEWithLogitsLoss()
    model = DraftValueNet(numChamp = len(champDict) - 1).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    trainProp = 0.8
    valdProp = 0.1
    testProp = 0.1

    trainIndex = int((len(matchDF) * trainProp))
    valdIndex = int((len(matchDF) * valdProp)) + trainIndex

    trainDataset = MatchDataset(matchDF[:trainIndex], isTrain = True)
    valdDataset = MatchDataset(matchDF[trainIndex:valdIndex], isTrain = False)
    testDataset = MatchDataset(matchDF[valdIndex:], isTrain = False)

    print(f"len of trainDataset{len(trainDataset)}")

    pin = torch.cuda.is_available()
    trainDataLoader = DataLoader(
        trainDataset,
        batch_size = 512,
        shuffle = True,
        num_workers = 4,
        pin_memory = pin
    )
    valdDataLoader = DataLoader(
        valdDataset,
        batch_size = 512,
        shuffle = False,
        num_workers = 4,
        pin_memory = pin
    )
    testDataLoader = DataLoader(
        testDataset,
        batch_size = 512,
        shuffle = False,
        num_workers = 4,
        pin_memory = pin
    )

    bestValLoss = float("inf")

    for epoch in range(epochs):
        model.train()
        trainLoss = 0.0

        #Training Loop
        for blueId, redId, bWin in trainDataLoader:
            blueId, redId, bWin = blueId.to(device), redId.to(device), bWin.to(device)
            optimizer.zero_grad()
            loss = criterion(model(blueId, redId), bWin)
            loss.backward()
            optimizer.step()
            trainLoss += loss.item() * len(bWin)
        trainLoss /= len(trainDataset)

        #Vald Loop
        model.eval()
        valLoss = 0.0
        valCorrect = 0
        with torch.no_grad():
            for blueId, redId, bWin in valdDataLoader:
                blueId, redId, bWin = blueId.to(device), redId.to(device), bWin.to(device)
                logits = model(blueId, redId)
                valLoss += criterion(logits, bWin).item() * len(bWin)
                preds = (torch.sigmoid(logits) >= 0.5).float()
                valCorrect += (preds == bWin).sum().item()

        valLoss /= len(valdDataset)
        valAcc = valCorrect / len(valdDataset)
        scheduler.step()

        print(f"Epoch {epoch+1:02d} | Train BCE: {trainLoss:.4f} | Val BCE: {valLoss:.4f} | Val Acc: {valAcc:.2%}")

        if valLoss < bestValLoss:
            bestValLoss = valLoss
            torch.save(model.state_dict(), "best_draft_model.pt")
