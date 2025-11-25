import unittest
from board import Board, Point3D
from tile import Tile
from game import HexGame

class TestRecycling(unittest.TestCase):
    def setUp(self):
        self.board = Board()
        self.game = HexGame(self.board)

    def test_empty_hand_trigger(self):
        print("\nTesting Empty Hand Trigger...")
        # Force blue to have 0 tiles
        self.game.blue_tiles_remaining = 0
        self.game.current_player = 'blue'
        
        # Setup board with some safe tiles to remove
        self.board.place_tile(Tile('blue', is_king=True), 0, 0, 0)
        self.board.place_tile(Tile('blue'), 1, 0, 0) # Safe to remove
        
        # Switch turn (simulating end of previous turn leading into blue's turn)
        # Actually switch_turn switches FROM current to next.
        # So if we want to test Blue entering recycling, we need to be Red, then switch to Blue.
        self.game.current_player = 'red'
        self.game.red_tiles_remaining = 5
        self.game.blue_tiles_remaining = 0
        
        self.game.switch_turn()
        
        self.assertEqual(self.game.current_player, 'blue')
        self.assertEqual(self.game.turn_state, 'recycling')
        self.assertTrue(len(self.game.valid_removals) > 0)
        print("Empty hand trigger passed.")

    def test_valid_removals_logic(self):
        print("\nTesting Valid Removals Logic...")
        self.board.tiles.clear()
        
        # Setup:
        # (0,0,0) Blue King
        # (1,0,0) Blue Tile (Safe)
        # (0,1,0) Blue Tile (Supporting (0,0,1))
        # (0,0,1) Blue Tile (Supported by above)
        
        self.board.place_tile(Tile('blue', is_king=True), 0, 0, 0)
        self.board.place_tile(Tile('blue'), 1, 0, 0)
        self.board.place_tile(Tile('blue'), 0, 1, 0)
        self.board.place_tile(Tile('blue'), 1, 1, 0) # Need 3 base for 1 upper
        
        # Place upper tile
        # (0,0,1) needs (0,0,0), (1,0,0), (0,1,0)
        self.board.place_tile(Tile('blue'), 0, 0, 1)
        
        valid_removals = self.board.get_valid_removals('blue')
        valid_coords = [(c.q, c.r, c.z) for c in valid_removals]
        
        print(f"Valid removals: {valid_coords}")
        
        # (0,0,1) should be valid (top of stack)
        print(f"Is (0,0,1) supporting anything? {self.board.is_supporting_anything(Point3D(0,0,1))}")
        print(f"Is (0,0,1) safe to remove? {self.board.simulate_removal(Point3D(0,0,1))}")
        self.assertIn((0, 0, 1), valid_coords)
        
        # (1,1,0) should be valid (not supporting (0,0,1))
        self.assertIn((1, 1, 0), valid_coords)
        
        # (0,0,0), (1,0,0), (0,1,0) should NOT be valid because they support (0,0,1)
        self.assertNotIn((0, 0, 0), valid_coords)
        self.assertNotIn((1, 0, 0), valid_coords)
        self.assertNotIn((0, 1, 0), valid_coords)
        print("Valid removals logic passed.")

    def test_suicide_prevention(self):
        print("\nTesting Suicide Prevention...")
        self.board.tiles.clear()
        
        # Setup:
        # Blue King at (0,0,0)
        # Blue Tile at (1,0,0)
        # Enemy (Red) at (2,0,0)
        # If Blue removes (1,0,0), King at (0,0,0) might be exposed or overwhelmed?
        # Let's try a simpler chain reaction case.
        # King at (0,0,0). Neighbor (1,0,0).
        # If (1,0,0) is removed, King has 0 allies.
        # If there is an enemy at (-1, 0, 0), King has 1 enemy.
        # King score: Ally 0, Enemy 1 -> Die.
        
        self.board.place_tile(Tile('blue', is_king=True), 0, 0, 0)
        self.board.place_tile(Tile('blue'), 1, 0, 0) # The protector
        self.board.place_tile(Tile('red'), -1, 0, 0) # The threat
        
        # Verify King is currently safe
        # King neighbors: (1,0,0) Blue, (-1,0,0) Red.
        # Ally: 1, Enemy: 1. Ally >= Enemy -> Safe.
        
        # If we remove (1,0,0):
        # King neighbors: (-1,0,0) Red.
        # Ally: 0, Enemy: 1. Ally < Enemy -> Die.
        
        # So (1,0,0) should NOT be a valid removal.
        valid_removals = self.board.get_valid_removals('blue')
        valid_coords = [(c.q, c.r, c.z) for c in valid_removals]
        
        print(f"Valid removals with threat: {valid_coords}")
        self.assertNotIn((1, 0, 0), valid_coords)
        print("Suicide prevention passed.")

if __name__ == '__main__':
    unittest.main()
