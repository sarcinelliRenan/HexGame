from board import Board
from game import HexGame

# --- Main execution ---
if __name__ == "__main__":
    game_board = Board()
    game_board.setup_initial_board()
    game = HexGame(game_board)
    game.run()
