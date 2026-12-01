import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mammals import country_codes, norm, truth

def test_east_african_country_filter():
    assert country_codes("Kenya; Tanzania; Uganda; Rwanda; Burundi") == {"KE", "TZ", "UG", "RW", "BI"}
    assert country_codes("South Africa; Ethiopia") == set()

def test_tanzania_long_name():
    assert country_codes("United Republic of Tanzania") == {"TZ"}

def test_review_flag_values():
    assert truth("TRUE") and truth("1")
    assert not truth("0") and not truth("")

def test_scientific_name_normalisation():
    assert norm("Panthera leo") == "panthera leo"
