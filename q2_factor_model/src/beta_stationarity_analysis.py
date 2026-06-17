import pandas as pd
import statsmodels.api as sm
import matplotlib.pyplot as plt

from statsmodels.tsa.stattools import adfuller


class BetaStabilityAnalyser:

    def __init__(
        self,
        y: pd.Series,
        X: pd.DataFrame,
        betas: pd.Series
    ):

        self.y = y
        self.X = X

        self.betas = betas

        self.rolling_betas = None

    def calculate_rolling_betas(
        self,
        window=36
    ):

        rolling_betas = pd.DataFrame(
            index=self.X.index[window - 1:]
        )

        factor_names = (
            self.betas.index.tolist()
        )

        for i in range(
            window - 1,
            len(self.X)
        ):

            X_window = (
                self.X.iloc[
                    i - window + 1:i + 1
                ][factor_names]
            )

            y_window = (
                self.y.iloc[
                    i - window + 1:i + 1
                ]
            )

            model = sm.OLS(
                y_window,
                sm.add_constant(X_window)
            ).fit()

            rolling_betas.loc[
                rolling_betas.index[
                    i - window + 1
                ],
                factor_names
            ] = model.params.drop(
                "const"
            )

        self.rolling_betas = rolling_betas

        return rolling_betas

    def plot_rolling_betas(self):

        if self.rolling_betas is None:

            raise ValueError(
                "Run calculate_rolling_betas() first."
            )

        ax = self.rolling_betas.plot(
            figsize=(12, 6)
        )

        ax.set_title(
            "Rolling Beta Estimates"
        )

        ax.set_ylabel(
            "Beta"
        )

        plt.tight_layout()

        return ax

    def adf_stationarity_tests(self):

        if self.rolling_betas is None:

            raise ValueError(
                "Run calculate_rolling_betas() first."
            )

        results = []

        for factor in self.rolling_betas.columns:

            adf_result = adfuller(
                self.rolling_betas[
                    factor
                ].dropna()
            )

            p_value = adf_result[1]

            results.append({

                "Factor":
                    factor,

                "ADF Statistic":
                    adf_result[0],

                "p-value":
                    p_value,

                "Stationary":
                    p_value < 0.05

            })

        return pd.DataFrame(
            results
        )

    def beta_summary(self):

        if self.rolling_betas is None:

            raise ValueError(
                "Run calculate_rolling_betas() first."
            )

        return self.rolling_betas.describe().T