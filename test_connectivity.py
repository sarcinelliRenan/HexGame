from board import Board, Point3D
from tile import Tile

def test_connectivity():
    board = Board()
    
    # Setup a line of 3 blue tiles: (-1, 0, 0) - (0, 0, 0) - (1, 0, 0)
    # These are neighbors on the same layer.
    # (0,0,0) connects (-1,0,0) and (1,0,0).
    
    t1 = Tile('blue')
    t2 = Tile('blue', is_king=True) # King in the middle
    t3 = Tile('blue')
    
    board.place_tile(t1, -1, 0, 0)
    board.place_tile(t2, 0, 0, 0)
    board.place_tile(t3, 1, 0, 0)
    
    print("Board setup: (-1,0,0) - (0,0,0) - (1,0,0)")
    
    # Check valid removals for blue
    valid_removals = board.get_valid_removals('blue')
    print(f"Valid removals: {valid_removals}")
    
    # Expected: (-1,0,0) and (1,0,0) are valid. (0,0,0) is INVALID because it breaks connectivity.
    
    p_middle = Point3D(0, 0, 0)
    p_left = Point3D(-1, 0, 0)
    p_right = Point3D(1, 0, 0)
    
    if p_middle in valid_removals:
        print("FAIL: Middle tile (0,0,0) is marked as valid removal! Connectivity rule failed.")
    else:
        print("PASS: Middle tile (0,0,0) is correctly blocked.")
        
    if p_left in valid_removals and p_right in valid_removals:
        print("PASS: End tiles are valid removals.")
    else:
        print("FAIL: End tiles should be valid.")

    # Test 2: Triangle (all connected to all)
    # Add (0, -1, 0) which connects to (-1, 0, 0) and (1, 0, 0) ? No, let's check neighbors.
    # (0,0,0) neighbors: (1,0,0), (1,-1,0), (0,-1,0), (-1,0,0), (-1,1,0), (0,1,0)
    # So (0,-1,0) is neighbor of (0,0,0).
    # Is it neighbor of (-1,0,0)? (-1,0,0) neighbors: (0,0,0), (0,-1,0)... YES.
    # So adding (0,-1,0) makes a triangle with (-1,0,0) and (0,0,0).
    
    print("\nTest 2: Triangle")
    board.place_tile(Tile('blue'), 0, -1, 0)
    # Now (-1,0,0), (0,0,0), (0,-1,0) form a triangle.
    # (1,0,0) is attached to (0,0,0).
    
    # If we remove (0,0,0), is (1,0,0) still connected to the others?
    # (1,0,0) is ONLY connected to (0,0,0) in this setup.
    # So removing (0,0,0) should still be invalid because (1,0,0) becomes isolated.
    
    valid_removals = board.get_valid_removals('blue')
    if p_middle in valid_removals:
        print("FAIL: Middle tile (0,0,0) is marked as valid removal! It disconnects (1,0,0).")
    else:
        print("PASS: Middle tile (0,0,0) is correctly blocked.")

if __name__ == "__main__":
    test_connectivity()
