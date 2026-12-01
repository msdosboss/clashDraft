import torch
import polars as pl
from torch.utils.data import DataLoader
from model import DraftValueNet
from dataset import MatchDataset
from api import createChampionIds


def evaluate_at_k(model, testDf, champ_dict, k: int, device):
    ds = MatchDataset(testDf, isTrain=False, fixedK=k)
    loader = DataLoader(ds, batch_size=512, shuffle=False)
    criterion = torch.nn.BCEWithLogitsLoss()

    total_loss, correct, total = 0.0, 0, 0
    all_probs, all_targets, all_logits = [], [], []

    model.eval()
    with torch.no_grad():
        for b_id, r_id, win in loader:
            b_id, r_id, win = b_id.to(device), r_id.to(device), win.to(device)
            logits = model(b_id, r_id)
            total_loss += criterion(logits, win).item() * len(win)
            probs = torch.sigmoid(logits)
            correct += ((probs >= 0.5).float() == win).sum().item()
            total += len(win)
            all_probs.append(probs.cpu())
            all_targets.append(win.cpu())
            all_logits.append(logits.cpu())

    return (
        total_loss / total,
        correct / total,
        torch.cat(all_probs),
        torch.cat(all_targets),
        torch.cat(all_logits),
    )


def print_calibration(probs: torch.Tensor, targets: torch.Tensor):
    bins = [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65]
    print("\n--- Calibration (Full Draft k=0) ---")
    for low, high in zip(bins[:-1], bins[1:]):
        mask = (probs >= low) & (probs < high)
        count = mask.sum().item()
        if count > 0:
            print(f"[{low:.2f}, {high:.2f}) | n={count:5d} | Pred={probs[mask].mean():.3f} | Actual={targets[mask].mean():.3f}")

def score(blue_names, red_names):
    nameToId = {c.name: c.embeddingId for c in champDict.values()}
    empty = champDict[-1].embeddingId
    b = torch.tensor([[nameToId.get(n, empty) for n in blue_names]], dtype=torch.long, device=device)
    r = torch.tensor([[nameToId.get(n, empty) for n in red_names]], dtype=torch.long, device=device)
    with torch.no_grad():
        return torch.sigmoid(model(b, r)).item()

def run_probes(model, champ_dict, device):
    fullAd = ["Quinn", "Kindred", "Tristana", "Jinx", "Ashe"]
    armorComp = ["Malphite", "Rammus", "Yasuo", "Samira", "Nautilus"]
    print("\n--- Domain Sanity Probes ---")
    print(f"Armor Comp vs Full AD : {score(armorComp, fullAd):.2%}")
    print(f"Full AD vs Armor Comp : {score(fullAd, armorComp):.2%}")


if __name__ == "__main__":
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    champDict = createChampionIds()
    df = pl.read_parquet("matches.parquet").sample(fraction=1.0, shuffle=True, seed=42)
    testDf = df[int(len(df) * 0.9):]

    model = DraftValueNet(numChamp=len(champDict) - 1).to(device)
    model.load_state_dict(torch.load("best_draft_model.pt", map_location=device))

    for k in [8, 5, 2, 0]:
        loss, acc, probs, targets, _ = evaluate_at_k(model, testDf, champDict, k, device)
        print(f"Mask k={k} | Test BCE: {loss:.4f} | Test Acc: {acc:.2%}")
        if k == 0:
            print_calibration(probs, targets)

    run_probes(model, champDict, device)
