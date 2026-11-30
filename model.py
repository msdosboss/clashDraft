import torch

class DraftValueNet(torch.nn.Module):
    def __init__(self, numChamp: int, dChamp: int = 24, dRole: int = 8):
        super().__init__()
        self.champEmb = torch.nn.Embedding(numChamp + 1, dChamp)
        self.roleEmb = torch.nn.Embedding(5, dRole)
        dModel = dChamp + dRole
        layer = torch.nn.TransformerEncoderLayer(dModel, nhead = 4, dim_feedforward=64, dropout=0.15, batch_first=True, norm_first=True)
        self.teamEnc = torch.nn.TransformerEncoder(layer, num_layers=2)
        # Input is [R, B, R-B] Each team (R/B) has 5 Champs (size=dModel) which is represented by 
        self.head = torch.nn.Sequential(
            torch.nn.Linear(dModel * 3 * 5, 128), torch.nn.LayerNorm(128), torch.nn.GELU(),
            torch.nn.Dropout(0.25), torch.nn.Linear(128, 1)
        )

    def encodeTeam(self, ids: torch.Tensor) -> torch.Tensor:
        roles = torch.arange(5, device=ids.device).expand_as(ids)
        x = torch.cat([self.champEmb(ids), self.roleEmb(roles)], dim=-1)
        return self.teamEnc(x).flatten(start_dim=1)

    def forward(self, blueIds: torch.Tensor, redIds: torch.Tensor):
        b, r = self.encodeTeam(blueIds), self.encodeTeam(redIds)
        return self.head(torch.cat([b, r, b - r], dim=-1)).squeeze(-1)
