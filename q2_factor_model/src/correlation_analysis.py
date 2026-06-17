import seaborn as sns
import matplotlib.pyplot as plt


class CorrelationAnalyser:

    @staticmethod
    def correlation_matrix(df):

        return df.corr()

    @staticmethod
    def heatmap(df):

        corr = df.corr()

        plt.figure(figsize=(10,8))

        sns.heatmap(
            corr,
            annot=True,
            cmap="coolwarm"
        )

        plt.show()