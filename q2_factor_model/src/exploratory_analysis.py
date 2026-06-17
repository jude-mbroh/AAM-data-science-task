import matplotlib.pyplot as plt


class ExploratoryAnalysis:

    @staticmethod
    def boxplots(df):

        df.plot(
            kind="box",
            figsize=(12,6)
        )

        plt.show()

    @staticmethod
    def histograms(df):

        df.hist(
            figsize=(12,8)
        )

        plt.show()

    @staticmethod
    def cumulative_returns(
        returns
    ):

        cumulative = (1 + returns).cumprod()

        cumulative.plot(
            figsize=(12,6)
        )

        plt.title("Cumulative Returns")

        plt.show()

        return cumulative