import json
from importlib.resources import files
import pytest
from rv2_gomoku.coordinates import opening_transform
from rv2_gomoku import StrategyBook, Solver, to_square, transform, Layout


@pytest.fixture(scope='module')
def book():
    return StrategyBook()


def test_book_counts(book):
    assert book.statistics()==dict(branch_nodes=26867,integer_leaves=23701,max_record_plies=27,
        root_state_count=36,max_annotated_total_plies=35)
    assert book.lookup().moves==(to_square('h8'),)
    assert not book.lookup(['a1']).found
    with pytest.raises(ValueError):book.lookup(['h8','h8'])


@pytest.mark.parametrize('code',range(8))
def test_book_symmetry_and_no_mutation(book,code):
    record=[to_square(c) for c in ['h8','h10','g7']]
    base=book.lookup(record)
    # Use an asymmetric second move for unambiguous symmetry equivalence.
    record=[to_square(c) for c in ['h8','j11']]
    base=book.lookup(record)
    rotated=book.lookup([transform(s,code) for s in record])
    assert rotated.found
    assert set(rotated.moves)=={transform(s,code) for s in base.moves}
    assert book.lookup(record)==base


def test_all_published_paths_structurally_legal():
    tree=json.loads(files('rv2_gomoku').joinpath('data/gomoku.json').read_text())
    leaves=0
    def walk(node,occupied,depth):
        nonlocal leaves
        if isinstance(node,int):
            assert node>=1
            assert depth+node-1<=35
            assert (depth+node-1)%2==1  # annotations end on Black's move
            leaves+=1
        else:
            assert node
            for coord,child in node.items():
                s=to_square(coord)
                assert s not in occupied
                walk(child,occupied|{s},depth+1)
    walk(tree,set(),0)
    assert leaves==23701


def test_leaf_and_beyond_are_not_proofs(book):
    tree=book._tree
    record=[]
    while isinstance(tree,dict):
        coord=next(iter(tree))
        record.append(to_square(coord));tree=tree[coord]
    code=opening_transform(record[1])
    record=[transform(s,code) for s in record]
    hit=book.lookup(record)
    assert hit.found and hit.at_leaf and not hit.moves
    empty=next(s for s in Layout(record).legal_moves())
    assert not book.lookup(record+[empty]).found
