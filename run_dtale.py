import pandas as pd
import dtale

df = pd.read_excel("salon_social_conversion_synthetic_2400.xlsx")
d = dtale.show(df, subprocess=False)
d.open_browser()