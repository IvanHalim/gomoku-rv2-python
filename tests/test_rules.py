"""Independent rule checks and regressions for intentional upstream fixes."""
import random
import pytest
from rv2_gomoku import (BLACK, WHITE, Layout, Line, Game, Solver, PatternType as T,
                        SearchLimits, estimate, to_square, to_coord, transform)
from rv2_gomoku.coordinates import ALL_SQUARES, opening_transform
from rv2_gomoku.line import line_number, line_offset, pos_square, line_length


def naive_winners(stones):
    """Plain coordinate-run detector, independent of patterns and packed lines."""
    board = {(s >> 4, s & 15): h for s,h in stones.items()}
    winners=set()
    for (r,c),h in board.items():
        for dr,dc in ((1,0),(0,1),(1,1),(1,-1)):
            if board.get((r-dr,c-dc))==h:
                continue
            length=0
            while board.get((r+length*dr,c+length*dc))==h:
                length+=1
            if length==5:winners.add(h)
    return winners


def naive_winning_moves(stones, hand):
    """Check runs through each candidate without invoking the port's scanner."""
    board = {(s >> 4, s & 15): h for s,h in stones.items()}
    wins=[]
    for s in ALL_SQUARES:
        if s in stones:continue
        r,c=s>>4,s&15
        for dr,dc in ((1,0),(0,1),(1,1),(1,-1)):
            count=1
            for sign in (-1,1):
                k=1
                while board.get((r+sign*k*dr,c+sign*k*dc))==hand:
                    count+=1;k+=1
            if count==5:
                wins.append(s);break
    return tuple(wins)


def test_coordinates_and_line_roundtrips():
    for s in ALL_SQUARES:
        assert to_square(to_coord(s))==s
        for d in range(4):
            n,o=line_number(d,s),line_offset(d,s)
            assert 0<=o<line_length(n)
            assert pos_square(n,o)==s


@pytest.mark.parametrize('bad',['p1','a0','h16','h08',' h8','h8x','',-1,15,239,240,True,1.5,None])
def test_bad_coordinates(bad):
    with pytest.raises(ValueError):to_square(bad)


@pytest.mark.parametrize('code',range(8))
def test_symmetry_and_opening(code):
    for s in ALL_SQUARES:
        assert transform(transform(s,code),code,True)==s
        if s!=0x77:
            canonical=transform(s,opening_transform(s),True)
            assert canonical in Layout(['h8']).availables()
    l=Layout(['h8','h10','g7','j11','g8','b1'])
    other=Layout([transform(to_square(s),code) for s in ['h8','h10','g7','j11','g8','b1']])
    assert l.canonical_key()==other.canonical_key()
    assert l.trans_code(other)>=0
    assert l.canonical_key()!=l.swap_hand().canonical_key()


@pytest.mark.parametrize('hand',[BLACK,WHITE])
@pytest.mark.parametrize('direction',[(1,0),(0,1),(1,1),(1,-1)])
@pytest.mark.parametrize('length',[4,5,6,7])
def test_exact_five_rule(hand,direction,length):
    dr,dc=direction
    stones=[((3+i*dr)<<4)|(8+i*dc) for i in range(length)]
    l=Layout.from_stones(stones if hand==BLACK else (),stones if hand==WHITE else ())
    assert {f.hand for f in l.winning_figures()}==({hand} if length==5 else set())
    assert naive_winners(l.stones())==({hand} if length==5 else set())


def test_random_winners_independent():
    rng=random.Random(311)
    for _ in range(150):
        moves=rng.sample(list(ALL_SQUARES),rng.randrange(60,200))
        l=Layout(moves)
        assert {f.hand for f in l.winning_figures()}==naive_winners(l.stones())


def test_make_undo_and_empty_constructor():
    record=['h8','i9','g7','j10','g8','j11']
    l=Layout()
    assert l.hand==BLACK and l.count==0 and l.get_stone('a1')==-1
    positions=[l]
    for s in record:
        l=l.make_move(s);positions.append(l)
    assert positions[0].stones()=={}
    for s,previous in zip(reversed(record),reversed(positions[:-1])):
        l=l.back_move(s)
        assert l.stones()==previous.stones()
        assert l.hand==previous.hand and l.count==previous.count
        assert sorted((f.number,f.offset,f.hand,f.pattern.template) for f in l.figures)==sorted((f.number,f.offset,f.hand,f.pattern.template) for f in previous.figures)
    with pytest.raises(ValueError):l.back_move('h8')
    with pytest.raises(ValueError):Layout(['h8','h8'])


def test_zero_filter_and_expanding_swap():
    l=Layout(['f8','a1','g8','a2','h8','a3','i8','b1'])
    only_fives=l.align_type(0)
    assert only_fives.figures==()
    assert only_fives.swap_hand(15).figures
    line=next(x for x in l.lines if x.number==7)
    assert line.find_figures(0)==()


def test_line_occupied_remove_bounds():
    line=Line(7).put_stone(0,1)
    with pytest.raises(ValueError):line.put_stone(0,0)
    with pytest.raises(ValueError):line.remove_stone(0,0)
    with pytest.raises(ValueError):line.put_stone(15,1)
    assert line.remove_stone(0,1)==Line(7)


def test_game_terminal_and_undo():
    game=Game(['f8','a1','g8','a2','h8','a3','i8','b1','j8'])
    assert game.layout.winner==BLACK
    assert game.suggest(Solver(use_book=False)).source=='terminal'
    with pytest.raises(ValueError):game.play('b2')
    game.undo()
    assert not game.layout.terminal
    assert game.layout.count==8
    with pytest.raises(ValueError):Game().undo()
    assert len(Layout(['a1']).availables())==224


def test_immediate_win_candidates_independent():
    l=Layout(['f8','a1','g8','a2','h8','a3','i8','b1'])
    r=estimate(l,compute_target=225)
    assert r.state==2
    assert set(r.moves)==set(naive_winning_moves(l.stones(),BLACK))=={to_square('e8'),to_square('j8')}


def test_open_three_against_all_legal_defenses():
    l=Layout(['f8','a1','g8','a2','h8','b1'])
    r=estimate(l,compute_target=225)
    assert r.state==4
    assert set(r.moves)=={to_square('e8'),to_square('i8')}
    for attack in r.moves:
        stones={**l.stones(),attack:BLACK}
        assert not naive_winning_moves(stones,WHITE)
        for defense in ALL_SQUARES:
            if defense in stones:continue
            after={**stones,defense:WHITE}
            assert WHITE not in naive_winners(after)
            assert naive_winning_moves(after,BLACK), to_coord(defense)


def test_forced_block_and_counterwin_priority():
    l=Layout(['e8','f8','a1','g8','a3','h8','b1','i8'])
    assert naive_winning_moves(l.stones(),WHITE)==(to_square('j8'),)
    rec=Solver(use_book=False,estimate_depth=3).recommend(layout=l)
    assert rec.coordinates==('j8',)
    # Black can win immediately even while White threatens a win elsewhere.
    l=Layout.from_stones(['f8','g8','h8','i8'],['f6','g6','h6','i6'],BLACK)
    r=estimate(l,compute_target=225)
    assert r.state==2 and set(r.moves)==set(naive_winning_moves(l.stones(),BLACK))


def test_budget_and_no_false_proof():
    l=Layout(['f8','a1','g8','a3'])
    r=estimate(l,compute_target=225,limits=SearchLimits(1,None))
    assert r.limited and r.limit_reason=='node limit' and r.state==0 and r.root.edges is None and r.nodes==1
    r=estimate(l,compute_target=225,limits=SearchLimits(None,1e-12))
    assert r.limited and r.limit_reason=='time limit' and r.state==0
    rec=Solver(use_book=False,limits=SearchLimits(1,None)).recommend(layout=l)
    assert rec.source=='heuristic' and rec.moves
    assert all(l.get_stone(s)==-1 for s in rec.moves)


def test_unknown_is_not_a_draw_and_sparse_fallback():
    for record in ([],['a1'],['a1','o15']):
        l=Layout(record)
        assert estimate(l).state==0
        rec=Solver(use_book=False,estimate_depth=0).recommend(record)
        assert rec.source=='heuristic' and rec.moves
        assert all(l.get_stone(s)==-1 for s in rec.moves)
    with pytest.raises(ValueError):estimate(Layout(),estimate_depth=-1)
    with pytest.raises(ValueError):SearchLimits(0,None)
    with pytest.raises(ValueError):Solver().recommend(['h8'],layout=Layout())
