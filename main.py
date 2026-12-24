# main.py
import sys
from engine import Player, ConsoleDisplay



def main():
    if len(sys.argv) < 2:
        print("Использование: python main.py <script.txt>")
        return
    player = Player(sys.argv[1], ConsoleDisplay())
    player.run()


if __name__ == "__main__":
    main()