import statsmodels.api as sm
import pandas as pd


class OLSRegression:

    def __init__(
        self,
        y,
        X
    ):
        self.y = y
        self.X = sm.add_constant(X)

        self.model = None
        self.results = None

    def fit(self):

        self.model = sm.OLS(
            self.y,
            self.X
        )

        self.results = self.model.fit()

        return self.results

    def summary(self):

        return self.results.summary()

    def coefficients(self):

        return self.results.params

    def alpha(self):

        return self.results.params["const"]

    def betas(self):

        return self.results.params.drop("const")
    
    def backward_elimination(self, threshold=0.05):

        X_working = self.X.copy()
        y = self.y

        feature_cols = [
            col for col in X_working.columns
            if col != "const"
        ]

        step_history = []
        dropped_vars = []

        while len(feature_cols) > 0:

            model = sm.OLS(y, X_working).fit()

            pvals = model.pvalues.drop(
                "const",
                errors="ignore"
            )

            max_p = pvals.max()
            max_p_name = pvals.idxmax()

            step_history.append({
                "step": len(step_history) + 1,
                "n_features": len(feature_cols),
                "max_p_value": max_p,
                "max_p_variable": max_p_name,
                "adj_r2": model.rsquared_adj,
                "AIC": model.aic,
                "BIC": model.bic,
                "removed": None
            })

            if max_p < threshold:

                self.backward_model = model

                self.backward_results = {
                    "final_model": model,
                    "step_history": pd.DataFrame(step_history),
                    "dropped_variables": dropped_vars,
                    "final_features": feature_cols
                }

                return self.backward_results

            X_working = X_working.drop(
                columns=[max_p_name]
            )

            feature_cols.remove(max_p_name)

            dropped_vars.append(max_p_name)

            step_history[-1]["removed"] = max_p_name

        model = sm.OLS(y, X_working).fit()

        self.backward_model = model

        self.backward_results = {
            "final_model": model,
            "step_history": pd.DataFrame(step_history),
            "dropped_variables": dropped_vars,
            "final_features": []
        }

        return self.backward_results