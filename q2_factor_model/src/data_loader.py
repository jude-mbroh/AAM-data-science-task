import pandas as pd

class ExcelLoader:

    def __init__(self, filepath: str):
        self.filepath = filepath

    
    def load_data(self) -> pd.DataFrame:

        return pd.read_excel(self.filepath, sheet_name='returns data')