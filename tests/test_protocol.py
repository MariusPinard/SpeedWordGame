import pytest
from speedwordgame.protocol import decode, encode, new_id


@pytest.mark.parametrize("raw", ["{", "[]", '{"v":true}', '{"v":2}', '{"v":1}'])
def test_ignore_malformed_message(raw):
    assert decode("manche", raw) is None


def test_v1_unicode_and_start():
    m = dict(gameId=new_id(), roundId=new_id(), difficulty="easy", phase="start", word="château")
    assert decode("manche", encode(m)) == {"v": 1, **m}
    assert decode("manche", encode(dict(m, phase=[]))) is None


def test_player_result_disallows_boolean_ms():
    m = dict(gameId=new_id(), roundId=new_id(), status="correct", elapsedMs=True)
    assert decode("resultatJoueur", encode(m)) is None
