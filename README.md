# Blackjack Simulator

A web-based Blackjack simulator developed for the University of Delaware's CISC106 final project using Python and Drafter. Players can practice Blackjack with virtual credits, set a target balance, and play against a computer-controlled dealer without risking real money.

## Links

- **Link: [https://ritwiksi.github.io/blackjack_sim/](https://ritwiksi.github.io/blackjack_sim/)**
- **Demonstration video: [Link](https://drive.google.com/file/d/10xGQMDNf9iKGuZAKkLNegcT1aXRTnMzt/view?usp=sharing)** 

## Features

- Custom starting balance, target balance, and wagers
- Hit, stand, double down, and split
- Standard 52-card deck and 3:2 natural Blackjack payout
- Animated card dealing and dealer reveals
- Round history and end-of-session summary
- Rules and instructions page
- Four color themes: Classic Casino, Midnight Blue, Crimson, and Obsidian
- Responsive layout and audio feedback for insufficient credits

## Project Documentation

### [Final Project Worksheets](documentation/worksheets/)

| Part | Worksheet |
| --- | --- |
| 0 | [Pick a Problem](documentation/worksheets/Ritwik%20Singh-%20CS1%20Final%20Project%200_%20Pick%20a%20Problem.pdf) |
| 1 | [Design](documentation/worksheets/Ritwik%20SIngh-%20CS1%20Final%20Project%201_%20Design.pdf) |
| 3 | [Feedback](documentation/worksheets/Ritwik%20Singh%20-%20CS1%20Final%20Project%203_%20Feedback.pdf) |
| 4 | [Update](documentation/worksheets/Ritwik%20Singh_%20CS1%20Final%20Project%204_%20Update%20%281%29.pdf) |

### [AI Development Conversations](documentation/ai_conversations/)

- [Game Inspiration](documentation/ai_conversations/ai_conversation_Game_Inspiration.pdf)
- [Game Design](documentation/ai_conversations/ai_conversation_Game_Design.pdf)
- [Code Creation](documentation/ai_conversations/ai_conversation_Code_Creation.pdf)
- [Final Polish](documentation/ai_conversations/ai_conversation_final_polish.pdf)

## Implementation

The application is written in [main.py](main.py) using Python and the Drafter framework. It uses dataclasses to manage game state, player hands, and round records, along with routes for navigation and gameplay. The source also includes tests for game logic and settings.

The website is deployed through GitHub Pages using the repository's GitHub Actions workflow.

## Developer

Ritwik Singh — University of Delaware, CISC106, Fall 2026
