import torch
from model import DraftValueNet
from draftState import DraftState
from api import createChampionIds

def loadModel(fileName: str, champDict, temp: float = 1.0):
    device = torch.device("cuda" if torch.cuda_is_available() else "cpu")
    model = DraftValueNet(numChamps = len(champDict) - 1).to(device)
    model.load_state_dict(torch.load(fileName, map_location = device))
    model.eval()
    model.temperature = temp
    return model

def evaluateStates(model, states: list[DraftState], allySide: int):
    blueTensors = list()
    redTensors = list()
    for state in states:
        tensors = state.toTensor
        blueTensors.append(tensors[0])
        redTensors.append(tensors[1])

    blueBatch = torch.stack(blueTensors)
    redBatch = torch.stack(redTensors)
    with torch.no_grad():
        probs = torch.sigmoid(model(blueBatch, redBatch)) / model.temperature

    if(allySide == RED):
        probs = 1.0 - probs

    return probs.tolist()
