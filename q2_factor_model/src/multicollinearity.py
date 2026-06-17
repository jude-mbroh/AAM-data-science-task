import pandas as pd

from statsmodels.stats.outliers_influence import variance_inflation_factor


class MulticollinearityAnalyser:

    @staticmethod
    def vif_table(X):

        vif = pd.DataFrame()

        vif["Variable"] = X.columns

        vif["VIF"] = [
            variance_inflation_factor(
                X.values,
                i
            )
            for i in range(len(X.columns))
        ]

        return vif