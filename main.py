from board import Board
from game import HexGameGUI
from game_engine import GameEngine

# --- Main execution ---
if __name__ == "__main__":
    game_board = Board()
    game_board.setup_initial_board()
    engine = GameEngine(game_board)
    game = HexGameGUI(engine)
    game.run()
