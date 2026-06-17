class DataInspector:

    @staticmethod
    def overview(df):

        print("\nShape")
        print(df.shape)

        print("\nColumns")
        print(df.columns)

        print("\nDtypes")
        print(df.dtypes)

    @staticmethod
    def missing_values(df):

        return df.isna().sum()

    @staticmethod
    def summary_statistics(df):

        return df.describe()