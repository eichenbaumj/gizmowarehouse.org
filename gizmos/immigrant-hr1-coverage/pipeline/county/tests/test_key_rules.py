"""Group membership and eligibility rules on hand-built rows."""
import numpy as np
import pandas as pd

import config as C
from lib.key import assign_groups, eligibility_weight


def rows(**cols):
    n = len(next(iter(cols.values())))
    base = dict(POBP=[0] * n, ANC1P=[np.nan] * n, ANC2P=[np.nan] * n, LANP=[np.nan] * n)
    base.update(cols)
    return pd.DataFrame(base)


def test_third_country_births():
    d = rows(POBP=[231, 231, 242, 427, 427, 200, 327, 554],
             ANC1P=[600, 680, np.nan, 568, np.nan, np.nan, np.nan, np.nan],
             LANP=[np.nan, 1327, 2350, np.nan, 5150, np.nan, np.nan, np.nan])
    g = assign_groups(d).tolist()
    # Afghan ancestry born in Pakistan -> AFG; Pakistani Pashto speaker stays PAK;
    # Karen speaker born in Thailand -> BUR; Somali born in Kenya -> SOM;
    # Kenyan Swahili speaker -> OTHER; Cuba and COFA -> keepers
    assert g == ["AFG", "PAK", "BUR", "SOM", "OTHER", "AFG", "CUB", "COFA"]


def elig(abbr, ichia_child, ichia_preg, **cols):
    n = len(cols["AGEP"])
    base = dict(POVPIP=[100] * n, FER=[np.nan] * n, DIS=[2] * n, is_parent=[0] * n)
    base.update(cols)
    return eligibility_weight(pd.DataFrame(base), abbr, ichia_child, ichia_preg, 30)


def test_children_follow_ichia():
    assert elig("NY", True, True, AGEP=[5, 18]).tolist() == [0, 0]
    assert elig("AZ", False, False, AGEP=[5, 18]).tolist() == [1, 1]


def test_expansion_vs_nonexpansion_adults():
    assert elig("NY", True, True, AGEP=[30]).tolist() == [1]
    # Texas: childless adult no; parent under the 1931 limit (30 here) yes; parent above no
    assert elig("TX", True, False, AGEP=[30, 30, 30], is_parent=[0, 1, 1], POVPIP=[20, 20, 60]).tolist() == [0, 1, 0]
    # Wisconsin covers adults to 100% FPL
    assert elig("WI", True, True, AGEP=[30, 30], POVPIP=[90, 120]).tolist() == [1, 0]


def test_pregnancy_and_aged():
    assert elig("TX", True, False, AGEP=[25], FER=[1]).tolist() == [1]
    assert elig("NY", True, True, AGEP=[25], FER=[1]).tolist() == [0]
    assert elig("NY", True, True, AGEP=[70, 70], POVPIP=[90, 150]).tolist() == [1, 0]
