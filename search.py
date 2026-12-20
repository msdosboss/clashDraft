import torch
import json
from model import DraftValueNet
from draftState import DraftState
from draftState import DRAFT_ORDER
from api import createChampionIds
from draftState import RED
from draftState import BLUE
from scout import loadScoutReport
from scout import mapToRoles
from scout import loadGlobalPickRate

def loadModel(fileName: str, champDict, temp: float = 1.0):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = DraftValueNet(numChamp = len(champDict) - 1).to(device)
    model.load_state_dict(torch.load(fileName, map_location = device))
    model.eval()
    model.temperature = temp
    return model

def evaluateStates(model, states: list[DraftState], allySide: int):
    blueTensors = list()
    redTensors = list()
    for state in states:
        tensors = state.toTensor()
        blueTensors.append(tensors[0])
        redTensors.append(tensors[1])

    device = next(model.parameters()).device
    blueBatch = torch.stack(blueTensors).to(device)
    redBatch = torch.stack(redTensors).to(device)
    with torch.no_grad():
        probs = torch.sigmoid(model(blueBatch, redBatch) / model.temperature)

    if(allySide == RED):
        probs = 1.0 - probs

    return probs.tolist()

def getEnemyResponse(draftState, scoutReport, roleMappingDict, champDict, k: int = 5):
    emptyChamp = champDict[-1]
    enemyTeam = draftState.blueTeam if draftState.allySide == RED else draftState.redTeam
    openRoles = list()
    for role in enemyTeam:
        if(enemyTeam[role] == emptyChamp):
            openRoles.append(role)

    enemyPicks = list()
    for role in openRoles:
        puuid = roleMappingDict[role]
        playerScoutReport = scoutReport[puuid].finalPickDistribution[role]
        for champ in playerScoutReport:
            if(champ in draftState.unavailable):
                continue
            # (role, champ, playerScoutReport) -> (role, champApiId, prob)
            enemyPicks.append((role, champ, playerScoutReport[champ]))

    enemyPicks.sort(key=lambda pick: pick[2], reverse=True)
    enemyPicks = enemyPicks[:k]
    sumTotal = 0
    for pick in enemyPicks:
        sumTotal += pick[2]
    for i, _ in enumerate(enemyPicks):
        enemyPicks[i] = (enemyPicks[i][0], enemyPicks[i][1], enemyPicks[i][2] / sumTotal)

    return enemyPicks

def recommendPicks(model, draftState, scoutReport, roleMappingDict, champDict, n: int = 3):
    baseScore = evaluateStates(model, [draftState], draftState.allySide)[0]
    # list[(role, championName)]
    legalMoves = draftState.availableAllyPicks()
    # 19 is last pick and 11 is pick before ban
    if(draftState.step == 19 or draftState.step == 11 or DRAFT_ORDER[draftState.step + 1] == (draftState.allySide, "PICK")):
        stateChildren = list()
        for move in legalMoves:
            stateClone = draftState.clone()
            role = move[0]
            champApiId = stateClone.nameToChampEntry[move[1]].apiId
            stateClone.advanceState(champApiId, role)
            stateChildren.append(stateClone)
        childrenScores = evaluateStates(model, stateChildren, draftState.allySide)
        deltaScores = list()
        for childScore in childrenScores:
            deltaScores.append(childScore - baseScore)

        topIndices = sorted(range(len(deltaScores)), key=lambda i: deltaScores[i], reverse=True)[:n]
        topMoves = list()
        for index in topIndices:
            topMoves.append(legalMoves[index])

        return topMoves

    else:
        leafNodes = list()
        k = 5
        for move in legalMoves:
            childState = draftState.clone()
            role = move[0]
            champApiId = childState.nameToChampEntry[move[1]].apiId
            childState.advanceState(champApiId, role)
            # list[(role, champApiId, prob)]
            enemyMoves = getEnemyResponse(childState, scoutReport, roleMappingDict, champDict, k=k)
            for enemyMove in enemyMoves:
                leafState = childState.clone()
                while(DRAFT_ORDER[leafState.step][1] == "BAN"):
                    leafState.advanceState(-1)
                enemyRole = enemyMove[0]
                enemyChampApiId = enemyMove[1]
                leafState.advanceState(enemyChampApiId, enemyRole)
                leafNodes.append(leafState)

        leafScores = evaluateStates(model, leafNodes, draftState.allySide)
        deltaWRs = list()
        expectedValues = list()
        worstThreats = list()
        for i, move in enumerate(legalMoves):
            childState = draftState.clone()
            role = move[0]
            champApiId = childState.nameToChampEntry[move[1]].apiId
            childState.advanceState(champApiId, role)
            # list[(role, champApiId, prob)]
            enemyMoves = getEnemyResponse(childState, scoutReport, roleMappingDict, champDict, k=k)
            minWinProb = float("inf")
            expectedValue = 0.0
            worstThreat = enemyMoves[0][1]
            for j in range(k):
                winProb = leafScores[i * k + j]
                pickProb = enemyMoves[j][2]
                expectedValue += pickProb * winProb
                if(winProb < minWinProb):
                    minWinProb = winProb
                    worstThreat = enemyMoves[j][1]
            deltaWR = expectedValue - baseScore
            expectedValues.append(expectedValue)
            worstThreats.append(worstThreat)
            deltaWRs.append(deltaWR)

        topIndices = sorted(range(len(deltaWRs)), key=lambda i: deltaWRs[i], reverse=True)[:n]
        topMoves = list()
        for index in topIndices:
            topMoves.append(legalMoves[index])

        return topMoves


if __name__ == "__main__":
    fileNameScoutReport = "scoutReport.json"
    fileNameModel = "16.23.pt"
    fileNameAllyChampPool = "championPool.json"
    with open(fileNameAllyChampPool, "r", encoding="utf-8") as f:
        allyChampPool = json.load(f)
    globalPickRate = loadGlobalPickRate("matches.parquet")
    champDict = createChampionIds()
    scoutReport = loadScoutReport(fileNameScoutReport)
    draftState = DraftState(champDict, allyChampPool)
    roleMappingList = mapToRoles(scoutReport)
    roleMappingDict = {roleEntry[2]: roleEntry[0] for roleEntry in roleMappingList}
    model = loadModel(fileNameModel, champDict)
    enemyPicks = getEnemyResponse(draftState, scoutReport, roleMappingDict, champDict)
    for pick in enemyPicks:
        print(f"role: {pick[0]}, champ: {champDict[pick[1]].name}, prob: {pick[2]}")

    colorConstToStr = {
        BLUE: "blue",
        RED: "red"
    }
    draftState.assignAlliesRoles()
    while(draftState.step < 20):
        color = DRAFT_ORDER[draftState.step][0]
        action = DRAFT_ORDER[draftState.step][1]
        print(f"{colorConstToStr[color]} turn, to {action}")
        if(draftState.allySide == color):
            if(action == "PICK"):
                topPicks = recommendPicks(model, draftState, scoutReport, roleMappingDict, champDict)
                print(f"recommend picks: {topPicks}")
            champ = input("Enter in champ for ally: ")
            while(champ not in draftState.nameToChampEntry):
                print(f"Not correct entry of champ: {champ}")
                champ = input("Enter in champ for ally: ")
            if(action == "PICK"):
                role = input("Enter in the role for ally pick: ")
                draftState.advanceState(draftState.nameToChampEntry[champ].apiId, role)
            else:
                draftState.advanceState(draftState.nameToChampEntry[champ].apiId)

            if(DRAFT_ORDER[draftState.step - 1][1] == "PICK"):
                draftState.assignAlliesRoles()

        else:
            champ = input("Enter in champ for enemy: ")
            while(champ not in draftState.nameToChampEntry):
                print(f"Not correct entry of champ: {champ}")
                champ = input("Enter in champ for enemy: ")
            draftState.advanceState(draftState.nameToChampEntry[champ].apiId)
            if(DRAFT_ORDER[draftState.step - 1][1] == "PICK"):
                draftState.assignEnemyRoles(scoutReport, globalPickRate)

