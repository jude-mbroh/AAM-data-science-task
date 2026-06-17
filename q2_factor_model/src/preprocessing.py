import pandas as pd
import numpy as np


class DataPreprocessor:

    @staticmethod
    def convert_dates(
        df: pd.DataFrame,
        date_column: str
    ) -> pd.DataFrame:

        df = df.copy()

        df[date_column] = pd.to_datetime(df[date_column])

        return df

    @staticmethod
    def set_index(
        df: pd.DataFrame,
        index_column: str
    ) -> pd.DataFrame:

        df = df.copy()

        df = df.set_index(index_column)

        return df

    @staticmethod
    def sort_by_index(df):

        return df.sort_index()

    @staticmethod
    def drop_columns(
        df,
        columns
    ):

        return df.drop(columns=columns)

    @staticmethod
    def remove_missing(df):

        return df.dropna()

    @staticmethod
    def remove_outliers(df, columns=None):

        result = df.copy()

        if columns is None:
            columns = result.select_dtypes(include="number").columns

        mask = (
            (result[columns] >= -1)
            &
            (result[columns] <= 1)
        ).all(axis=1)

        return result[mask]