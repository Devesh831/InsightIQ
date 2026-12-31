from pathlib import Path

import pandas as pd

from app.models import Customer, Inventory, MarketingCampaign, Order, OrderItem, Payment, Product

TABLE_MODELS = {
    model.__tablename__: model
    for model in (Customer, Product, MarketingCampaign, Order, OrderItem, Payment, Inventory)
}


def extract_csv_files(source_dir: str | Path) -> dict[str, pd.DataFrame]:
    """Read CSVs named after known database tables and validate their headers."""
    root = Path(source_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"CSV source directory does not exist: {root}")
    extracted: dict[str, pd.DataFrame] = {}
    for path in sorted(root.glob("*.csv")):
        table_name = path.stem.lower()
        model = TABLE_MODELS.get(table_name)
        if model is None:
            continue
        frame = pd.read_csv(path)
        frame.columns = [str(column).strip().lower() for column in frame.columns]
        required = {
            column.name for column in model.__table__.columns
            if not column.nullable and column.default is None and column.server_default is None
            and not column.primary_key
        }
        missing = sorted(required - set(frame.columns))
        if missing:
            raise ValueError(f"{path.name} is missing required columns: {', '.join(missing)}")
        extracted[table_name] = frame
    return extracted
