import random

_ZOBRIST_RNG = random.Random(20261205)
_PIECE_TYPES = ("wp", "wN", "wB", "wR", "wQ", "wK", "bp", "bN", "bB", "bR", "bQ", "bK")

ZOBRIST_PIECES = {
    piece: [[_ZOBRIST_RNG.getrandbits(64) for _ in range(8)] for _ in range(8)]
    for piece in _PIECE_TYPES
}
ZOBRIST_SIDE = _ZOBRIST_RNG.getrandbits(64)
ZOBRIST_CASTLE = [_ZOBRIST_RNG.getrandbits(64) for _ in range(16)]
ZOBRIST_EP = [_ZOBRIST_RNG.getrandbits(64) for _ in range(8)]


class CastleRights:
    def __init__(self, wks, bks, wqs, bqs):
        self.wks = wks
        self.bks = bks
        self.wqs = wqs
        self.bqs = bqs

    def mask(self):
        return (
            (1 if self.wks else 0)
            | (2 if self.bks else 0)
            | (4 if self.wqs else 0)
            | (8 if self.bqs else 0)
        )


class GameState:
    def __init__(self):
        self.board = [
            ["bR", "bN", "bB", "bQ", "bK", "bB", "bN", "bR"],
            ["bp", "bp", "bp", "bp", "bp", "bp", "bp", "bp"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["wp", "wp", "wp", "wp", "wp", "wp", "wp", "wp"],
            ["wR", "wN", "wB", "wQ", "wK", "wB", "wN", "wR"],
        ]
        self.moveFunctions = {
            "p": self.getPawnMoves,
            "R": self.getRookMoves,
            "N": self.getKnightMoves,
            "B": self.getBishopMoves,
            "Q": self.getQueenMoves,
            "K": self.getKingMoves,
        }
        self.white_to_move = True
        self.move_log = []
        self.white_king_location = (7, 4)
        self.black_king_location = (0, 4)
        self.checkmate = False
        self.stalemate = False
        self.draw_by_repetition = False
        self.insufficient_material = False
        self.fifty_move_draw = False
        self.in_check = False
        self.pins = []
        self.checks = []
        self.enpassant_possible = ()
        self.enpassant_possible_log = [self.enpassant_possible]
        self.current_castling_rights = CastleRights(True, True, True, True)
        self.castle_rights_log = [CastleRights(True, True, True, True)]
        self.halfmove_clock = 0
        self.halfmove_log = [0]
        self.zobrist_hash = self.computeZobristHash()
        self.hash_history = [self.zobrist_hash]

    def computeZobristHash(self):
        h = 0
        for r in range(8):
            row = self.board[r]
            for c in range(8):
                piece = row[c]
                if piece != "--":
                    h ^= ZOBRIST_PIECES[piece][r][c]
        if not self.white_to_move:
            h ^= ZOBRIST_SIDE
        h ^= ZOBRIST_CASTLE[self.current_castling_rights.mask()]
        if self.enpassant_possible:
            h ^= ZOBRIST_EP[self.enpassant_possible[1]]
        return h

    def makeMove(self, move):
        h = self.zobrist_hash

        if self.enpassant_possible:
            h ^= ZOBRIST_EP[self.enpassant_possible[1]]
        h ^= ZOBRIST_CASTLE[self.current_castling_rights.mask()]

        h ^= ZOBRIST_PIECES[move.piece_moved][move.start_row][move.start_col]
        if move.piece_captured != "--" and not move.is_enpassant_move:
            h ^= ZOBRIST_PIECES[move.piece_captured][move.end_row][move.end_col]

        self.board[move.start_row][move.start_col] = "--"
        self.board[move.end_row][move.end_col] = move.piece_moved
        self.move_log.append(move)
        self.white_to_move = not self.white_to_move
        h ^= ZOBRIST_SIDE

        if move.piece_moved == "wK":
            self.white_king_location = (move.end_row, move.end_col)
        elif move.piece_moved == "bK":
            self.black_king_location = (move.end_row, move.end_col)

        if move.is_pawn_promotion:
            promoted = move.piece_moved[0] + move.promotion_piece
            self.board[move.end_row][move.end_col] = promoted
            h ^= ZOBRIST_PIECES[promoted][move.end_row][move.end_col]
        else:
            h ^= ZOBRIST_PIECES[move.piece_moved][move.end_row][move.end_col]

        if move.is_enpassant_move:
            captured_ep = self.board[move.start_row][move.end_col]
            h ^= ZOBRIST_PIECES[captured_ep][move.start_row][move.end_col]
            self.board[move.start_row][move.end_col] = "--"

        if move.piece_moved[1] == "p" and abs(move.start_row - move.end_row) == 2:
            self.enpassant_possible = ((move.start_row + move.end_row) // 2, move.start_col)
            h ^= ZOBRIST_EP[self.enpassant_possible[1]]
        else:
            self.enpassant_possible = ()

        if move.is_castle_move:
            if move.end_col - move.start_col == 2:
                rook = self.board[move.end_row][move.end_col + 1]
                h ^= ZOBRIST_PIECES[rook][move.end_row][move.end_col + 1]
                h ^= ZOBRIST_PIECES[rook][move.end_row][move.end_col - 1]
                self.board[move.end_row][move.end_col - 1] = rook
                self.board[move.end_row][move.end_col + 1] = "--"
            else:
                rook = self.board[move.end_row][move.end_col - 2]
                h ^= ZOBRIST_PIECES[rook][move.end_row][move.end_col - 2]
                h ^= ZOBRIST_PIECES[rook][move.end_row][move.end_col + 1]
                self.board[move.end_row][move.end_col + 1] = rook
                self.board[move.end_row][move.end_col - 2] = "--"

        self.enpassant_possible_log.append(self.enpassant_possible)

        self.updateCastleRights(move)
        self.castle_rights_log.append(
            CastleRights(
                self.current_castling_rights.wks,
                self.current_castling_rights.bks,
                self.current_castling_rights.wqs,
                self.current_castling_rights.bqs,
            )
        )
        h ^= ZOBRIST_CASTLE[self.current_castling_rights.mask()]

        if move.piece_moved[1] == "p" or move.is_capture:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1
        self.halfmove_log.append(self.halfmove_clock)

        self.zobrist_hash = h
        self.hash_history.append(h)

    def undoMove(self):
        if len(self.move_log) != 0:
            move = self.move_log.pop()
            self.board[move.start_row][move.start_col] = move.piece_moved
            self.board[move.end_row][move.end_col] = move.piece_captured
            self.white_to_move = not self.white_to_move

            if move.piece_moved == "wK":
                self.white_king_location = (move.start_row, move.start_col)
            elif move.piece_moved == "bK":
                self.black_king_location = (move.start_row, move.start_col)

            if move.is_enpassant_move:
                self.board[move.end_row][move.end_col] = "--"
                self.board[move.start_row][move.end_col] = move.piece_captured

            self.enpassant_possible_log.pop()
            self.enpassant_possible = self.enpassant_possible_log[-1]

            self.castle_rights_log.pop()
            cr = self.castle_rights_log[-1]
            self.current_castling_rights = CastleRights(cr.wks, cr.bks, cr.wqs, cr.bqs)

            if move.is_castle_move:
                if move.end_col - move.start_col == 2:
                    self.board[move.end_row][move.end_col + 1] = self.board[move.end_row][move.end_col - 1]
                    self.board[move.end_row][move.end_col - 1] = "--"
                else:
                    self.board[move.end_row][move.end_col - 2] = self.board[move.end_row][move.end_col + 1]
                    self.board[move.end_row][move.end_col + 1] = "--"

            self.halfmove_log.pop()
            self.halfmove_clock = self.halfmove_log[-1]

            self.hash_history.pop()
            self.zobrist_hash = self.hash_history[-1]

            self.checkmate = False
            self.stalemate = False
            self.draw_by_repetition = False
            self.insufficient_material = False
            self.fifty_move_draw = False

    def updateCastleRights(self, move):
        if move.piece_captured == "wR":
            if move.end_row == 7:
                if move.end_col == 0:
                    self.current_castling_rights.wqs = False
                elif move.end_col == 7:
                    self.current_castling_rights.wks = False
        elif move.piece_captured == "bR":
            if move.end_row == 0:
                if move.end_col == 0:
                    self.current_castling_rights.bqs = False
                elif move.end_col == 7:
                    self.current_castling_rights.bks = False

        if move.piece_moved == "wK":
            self.current_castling_rights.wqs = False
            self.current_castling_rights.wks = False
        elif move.piece_moved == "bK":
            self.current_castling_rights.bqs = False
            self.current_castling_rights.bks = False
        elif move.piece_moved == "wR":
            if move.start_row == 7:
                if move.start_col == 0:
                    self.current_castling_rights.wqs = False
                elif move.start_col == 7:
                    self.current_castling_rights.wks = False
        elif move.piece_moved == "bR":
            if move.start_row == 0:
                if move.start_col == 0:
                    self.current_castling_rights.bqs = False
                elif move.start_col == 7:
                    self.current_castling_rights.bks = False

    def isRepetition(self, threshold=3):
        h = self.zobrist_hash
        limit = max(0, len(self.hash_history) - 1 - self.halfmove_clock)
        count = 0
        for i in range(len(self.hash_history) - 1, limit - 1, -2):
            if self.hash_history[i] == h:
                count += 1
                if count >= threshold:
                    return True
        return False

    def hasInsufficientMaterial(self):
        minors = []
        for r in range(8):
            row = self.board[r]
            for c in range(8):
                piece = row[c]
                if piece == "--" or piece[1] == "K":
                    continue
                if piece[1] in ("p", "Q", "R"):
                    return False
                minors.append((piece, (r + c) & 1))
        if len(minors) <= 1:
            return True
        if len(minors) == 2:
            (p1, sq1), (p2, sq2) = minors
            if p1[1] == "B" and p2[1] == "B" and sq1 == sq2:
                return True
        return False

    def getValidMoves(self):
        temp_castle_rights = CastleRights(
            self.current_castling_rights.wks,
            self.current_castling_rights.bks,
            self.current_castling_rights.wqs,
            self.current_castling_rights.bqs,
        )
        moves = []
        self.in_check, self.pins, self.checks = self.checkForPinsAndChecks()

        if self.white_to_move:
            king_row, king_col = self.white_king_location
        else:
            king_row, king_col = self.black_king_location

        if self.in_check:
            if len(self.checks) == 1:
                moves = self.getAllPossibleMoves()
                check = self.checks[0]
                check_row, check_col = check[0], check[1]
                piece_checking = self.board[check_row][check_col]
                valid_squares = []
                if piece_checking[1] == "N":
                    valid_squares = [(check_row, check_col)]
                else:
                    for i in range(1, 8):
                        valid_square = (king_row + check[2] * i, king_col + check[3] * i)
                        valid_squares.append(valid_square)
                        if valid_square[0] == check_row and valid_square[1] == check_col:
                            break
                for i in range(len(moves) - 1, -1, -1):
                    if moves[i].piece_moved[1] != "K":
                        if (moves[i].end_row, moves[i].end_col) not in valid_squares:
                            moves.remove(moves[i])
            else:
                self.getKingMoves(king_row, king_col, moves)
        else:
            moves = self.getAllPossibleMoves()
            if self.white_to_move:
                self.getCastleMoves(self.white_king_location[0], self.white_king_location[1], moves)
            else:
                self.getCastleMoves(self.black_king_location[0], self.black_king_location[1], moves)

        if len(moves) == 0:
            if self.in_check:
                self.checkmate = True
                self.stalemate = False
            else:
                self.stalemate = True
                self.checkmate = False
        else:
            self.checkmate = False
            self.stalemate = False

        self.draw_by_repetition = self.isRepetition(3)
        self.insufficient_material = self.hasInsufficientMaterial()
        self.fifty_move_draw = self.halfmove_clock >= 100

        self.current_castling_rights = temp_castle_rights
        return moves

    def inCheck(self):
        if self.white_to_move:
            return self.squareUnderAttack(self.white_king_location[0], self.white_king_location[1])
        return self.squareUnderAttack(self.black_king_location[0], self.black_king_location[1])

    def squareUnderAttack(self, row, col):
        """Fast ray-cast attack check without allocating Move objects."""
        enemy_color = "b" if self.white_to_move else "w"
        board = self.board

        pawn_dir = -1 if self.white_to_move else 1
        pr = row + pawn_dir
        if 0 <= pr <= 7:
            if col - 1 >= 0 and board[pr][col - 1] == enemy_color + "p":
                return True
            if col + 1 <= 7 and board[pr][col + 1] == enemy_color + "p":
                return True

        for dr, dc in ((-2, -1), (-2, 1), (-1, 2), (1, 2), (2, -1), (2, 1), (-1, -2), (1, -2)):
            nr, nc = row + dr, col + dc
            if 0 <= nr <= 7 and 0 <= nc <= 7 and board[nr][nc] == enemy_color + "N":
                return True

        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                kr, kc = row + dr, col + dc
                if 0 <= kr <= 7 and 0 <= kc <= 7 and board[kr][kc] == enemy_color + "K":
                    return True

        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            for i in range(1, 8):
                nr, nc = row + dr * i, col + dc * i
                if not (0 <= nr <= 7 and 0 <= nc <= 7):
                    break
                p = board[nr][nc]
                if p != "--":
                    if p[0] == enemy_color and (p[1] == "R" or p[1] == "Q"):
                        return True
                    break

        for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            for i in range(1, 8):
                nr, nc = row + dr * i, col + dc * i
                if not (0 <= nr <= 7 and 0 <= nc <= 7):
                    break
                p = board[nr][nc]
                if p != "--":
                    if p[0] == enemy_color and (p[1] == "B" or p[1] == "Q"):
                        return True
                    break

        return False

    def getAllPossibleMoves(self):
        moves = []
        turn_char = "w" if self.white_to_move else "b"
        board = self.board
        move_funcs = self.moveFunctions
        for row in range(8):
            board_row = board[row]
            for col in range(8):
                piece = board_row[col]
                if piece[0] == turn_char:
                    move_funcs[piece[1]](row, col, moves)
        return moves

    def checkForPinsAndChecks(self):
        pins = []
        checks = []
        in_check = False
        if self.white_to_move:
            enemy_color = "b"
            ally_color = "w"
            start_row, start_col = self.white_king_location
        else:
            enemy_color = "w"
            ally_color = "b"
            start_row, start_col = self.black_king_location

        directions = ((-1, 0), (0, -1), (1, 0), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
        board = self.board
        for j in range(8):
            direction = directions[j]
            possible_pin = ()
            for i in range(1, 8):
                end_row = start_row + direction[0] * i
                end_col = start_col + direction[1] * i
                if 0 <= end_row <= 7 and 0 <= end_col <= 7:
                    end_piece = board[end_row][end_col]
                    if end_piece[0] == ally_color and end_piece[1] != "K":
                        if possible_pin == ():
                            possible_pin = (end_row, end_col, direction[0], direction[1])
                        else:
                            break
                    elif end_piece[0] == enemy_color:
                        enemy_type = end_piece[1]
                        if (
                            (0 <= j <= 3 and enemy_type == "R")
                            or (4 <= j <= 7 and enemy_type == "B")
                            or (
                                i == 1
                                and enemy_type == "p"
                                and ((enemy_color == "w" and 6 <= j <= 7) or (enemy_color == "b" and 4 <= j <= 5))
                            )
                            or (enemy_type == "Q")
                            or (i == 1 and enemy_type == "K")
                        ):
                            if possible_pin == ():
                                in_check = True
                                checks.append((end_row, end_col, direction[0], direction[1]))
                                break
                            else:
                                pins.append(possible_pin)
                                break
                        else:
                            break
                else:
                    break

        knight_moves = ((-2, -1), (-2, 1), (-1, 2), (1, 2), (2, -1), (2, 1), (-1, -2), (1, -2))
        for move in knight_moves:
            end_row = start_row + move[0]
            end_col = start_col + move[1]
            if 0 <= end_row <= 7 and 0 <= end_col <= 7:
                end_piece = board[end_row][end_col]
                if end_piece[0] == enemy_color and end_piece[1] == "N":
                    in_check = True
                    checks.append((end_row, end_col, move[0], move[1]))

        return in_check, pins, checks

    def getPawnMoves(self, row, col, moves):
        piece_pinned = False
        pin_direction = ()
        for i in range(len(self.pins) - 1, -1, -1):
            if self.pins[i][0] == row and self.pins[i][1] == col:
                piece_pinned = True
                pin_direction = (self.pins[i][2], self.pins[i][3])
                self.pins.remove(self.pins[i])
                break

        if self.white_to_move:
            move_amount = -1
            start_row = 6
            enemy_color = "b"
            king_row, king_col = self.white_king_location
        else:
            move_amount = 1
            start_row = 1
            enemy_color = "w"
            king_row, king_col = self.black_king_location

        if 0 <= row + move_amount <= 7 and self.board[row + move_amount][col] == "--":
            if not piece_pinned or pin_direction == (move_amount, 0):
                moves.append(Move((row, col), (row + move_amount, col), self.board))
                if row == start_row and self.board[row + 2 * move_amount][col] == "--":
                    moves.append(Move((row, col), (row + 2 * move_amount, col), self.board))

        if col - 1 >= 0 and 0 <= row + move_amount <= 7:
            if not piece_pinned or pin_direction == (move_amount, -1):
                if self.board[row + move_amount][col - 1][0] == enemy_color:
                    moves.append(Move((row, col), (row + move_amount, col - 1), self.board))
                if (row + move_amount, col - 1) == self.enpassant_possible:
                    attacking_piece = blocking_piece = False
                    if king_row == row:
                        if king_col < col:
                            inside_range = range(king_col + 1, col - 1)
                            outside_range = range(col + 1, 8)
                        else:
                            inside_range = range(king_col - 1, col, -1)
                            outside_range = range(col - 2, -1, -1)
                        for i in inside_range:
                            if self.board[row][i] != "--":
                                blocking_piece = True
                        for i in outside_range:
                            square = self.board[row][i]
                            if square[0] == enemy_color and (square[1] == "R" or square[1] == "Q"):
                                attacking_piece = True
                            elif square != "--":
                                blocking_piece = True
                    if not attacking_piece or blocking_piece:
                        moves.append(Move((row, col), (row + move_amount, col - 1), self.board, is_enpassant_move=True))

        if col + 1 <= 7 and 0 <= row + move_amount <= 7:
            if not piece_pinned or pin_direction == (move_amount, 1):
                if self.board[row + move_amount][col + 1][0] == enemy_color:
                    moves.append(Move((row, col), (row + move_amount, col + 1), self.board))
                if (row + move_amount, col + 1) == self.enpassant_possible:
                    attacking_piece = blocking_piece = False
                    if king_row == row:
                        if king_col < col:
                            inside_range = range(king_col + 1, col)
                            outside_range = range(col + 2, 8)
                        else:
                            inside_range = range(king_col - 1, col + 1, -1)
                            outside_range = range(col - 1, -1, -1)
                        for i in inside_range:
                            if self.board[row][i] != "--":
                                blocking_piece = True
                        for i in outside_range:
                            square = self.board[row][i]
                            if square[0] == enemy_color and (square[1] == "R" or square[1] == "Q"):
                                attacking_piece = True
                            elif square != "--":
                                blocking_piece = True
                    if not attacking_piece or blocking_piece:
                        moves.append(Move((row, col), (row + move_amount, col + 1), self.board, is_enpassant_move=True))

    def getRookMoves(self, row, col, moves):
        piece_pinned = False
        pin_direction = ()
        for i in range(len(self.pins) - 1, -1, -1):
            if self.pins[i][0] == row and self.pins[i][1] == col:
                piece_pinned = True
                pin_direction = (self.pins[i][2], self.pins[i][3])
                if self.board[row][col][1] != "Q":
                    self.pins.remove(self.pins[i])
                break

        directions = ((-1, 0), (0, -1), (1, 0), (0, 1))
        enemy_color = "b" if self.white_to_move else "w"
        for direction in directions:
            for i in range(1, 8):
                end_row = row + direction[0] * i
                end_col = col + direction[1] * i
                if 0 <= end_row <= 7 and 0 <= end_col <= 7:
                    if not piece_pinned or pin_direction == direction or pin_direction == (-direction[0], -direction[1]):
                        end_piece = self.board[end_row][end_col]
                        if end_piece == "--":
                            moves.append(Move((row, col), (end_row, end_col), self.board))
                        elif end_piece[0] == enemy_color:
                            moves.append(Move((row, col), (end_row, end_col), self.board))
                            break
                        else:
                            break
                else:
                    break

    def getKnightMoves(self, row, col, moves):
        piece_pinned = False
        for i in range(len(self.pins) - 1, -1, -1):
            if self.pins[i][0] == row and self.pins[i][1] == col:
                piece_pinned = True
                self.pins.remove(self.pins[i])
                break

        if piece_pinned:
            return

        knight_moves = ((-2, -1), (-2, 1), (-1, 2), (1, 2), (2, -1), (2, 1), (-1, -2), (1, -2))
        ally_color = "w" if self.white_to_move else "b"
        for move in knight_moves:
            end_row = row + move[0]
            end_col = col + move[1]
            if 0 <= end_row <= 7 and 0 <= end_col <= 7:
                if self.board[end_row][end_col][0] != ally_color:
                    moves.append(Move((row, col), (end_row, end_col), self.board))

    def getBishopMoves(self, row, col, moves):
        piece_pinned = False
        pin_direction = ()
        for i in range(len(self.pins) - 1, -1, -1):
            if self.pins[i][0] == row and self.pins[i][1] == col:
                piece_pinned = True
                pin_direction = (self.pins[i][2], self.pins[i][3])
                self.pins.remove(self.pins[i])
                break

        directions = ((-1, -1), (-1, 1), (1, 1), (1, -1))
        enemy_color = "b" if self.white_to_move else "w"
        for direction in directions:
            for i in range(1, 8):
                end_row = row + direction[0] * i
                end_col = col + direction[1] * i
                if 0 <= end_row <= 7 and 0 <= end_col <= 7:
                    if not piece_pinned or pin_direction == direction or pin_direction == (-direction[0], -direction[1]):
                        end_piece = self.board[end_row][end_col]
                        if end_piece == "--":
                            moves.append(Move((row, col), (end_row, end_col), self.board))
                        elif end_piece[0] == enemy_color:
                            moves.append(Move((row, col), (end_row, end_col), self.board))
                            break
                        else:
                            break
                else:
                    break

    def getQueenMoves(self, row, col, moves):
        self.getBishopMoves(row, col, moves)
        self.getRookMoves(row, col, moves)

    def getKingMoves(self, row, col, moves):
        row_moves = (-1, -1, -1, 0, 0, 1, 1, 1)
        col_moves = (-1, 0, 1, -1, 1, -1, 0, 1)
        ally_color = "w" if self.white_to_move else "b"
        for i in range(8):
            end_row = row + row_moves[i]
            end_col = col + col_moves[i]
            if 0 <= end_row <= 7 and 0 <= end_col <= 7:
                end_piece = self.board[end_row][end_col]
                if end_piece[0] != ally_color:
                    if ally_color == "w":
                        self.white_king_location = (end_row, end_col)
                    else:
                        self.black_king_location = (end_row, end_col)
                    in_check, _, _ = self.checkForPinsAndChecks()
                    if not in_check:
                        moves.append(Move((row, col), (end_row, end_col), self.board))
                    if ally_color == "w":
                        self.white_king_location = (row, col)
                    else:
                        self.black_king_location = (row, col)

    def getCastleMoves(self, row, col, moves):
        if self.squareUnderAttack(row, col):
            return
        if (self.white_to_move and self.current_castling_rights.wks) or (
            not self.white_to_move and self.current_castling_rights.bks
        ):
            self.getKingsideCastleMoves(row, col, moves)
        if (self.white_to_move and self.current_castling_rights.wqs) or (
            not self.white_to_move and self.current_castling_rights.bqs
        ):
            self.getQueensideCastleMoves(row, col, moves)

    def getKingsideCastleMoves(self, row, col, moves):
        ally_rook = "wR" if self.white_to_move else "bR"
        if col + 3 <= 7 and self.board[row][col + 3] == ally_rook:
            if self.board[row][col + 1] == "--" and self.board[row][col + 2] == "--":
                if not self.squareUnderAttack(row, col + 1) and not self.squareUnderAttack(row, col + 2):
                    moves.append(Move((row, col), (row, col + 2), self.board, is_castle_move=True))

    def getQueensideCastleMoves(self, row, col, moves):
        ally_rook = "wR" if self.white_to_move else "bR"
        if col - 4 >= 0 and self.board[row][col - 4] == ally_rook:
            if self.board[row][col - 1] == "--" and self.board[row][col - 2] == "--" and self.board[row][col - 3] == "--":
                if not self.squareUnderAttack(row, col - 1) and not self.squareUnderAttack(row, col - 2):
                    moves.append(Move((row, col), (row, col - 2), self.board, is_castle_move=True))


class Move:
    ranks_to_rows = {"1": 7, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 0}
    rows_to_ranks = {v: k for k, v in ranks_to_rows.items()}
    files_to_cols = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6, "h": 7}
    cols_to_files = {v: k for k, v in files_to_cols.items()}

    def __init__(self, start_square, end_square, board, is_enpassant_move=False, is_castle_move=False, promotion_piece="Q"):
        self.start_row = start_square[0]
        self.start_col = start_square[1]
        self.end_row = end_square[0]
        self.end_col = end_square[1]
        self.piece_moved = board[self.start_row][self.start_col]
        self.piece_captured = board[self.end_row][self.end_col]
        self.is_pawn_promotion = (self.piece_moved == "wp" and self.end_row == 0) or (
            self.piece_moved == "bp" and self.end_row == 7
        )
        self.promotion_piece = promotion_piece
        self.is_enpassant_move = is_enpassant_move
        if self.is_enpassant_move:
            self.piece_captured = "wp" if self.piece_moved == "bp" else "bp"
        self.is_castle_move = is_castle_move
        self.is_capture = self.piece_captured != "--"
        self.moveID = self.start_row * 1000 + self.start_col * 100 + self.end_row * 10 + self.end_col

    def __eq__(self, other):
        if isinstance(other, Move):
            return self.moveID == other.moveID
        return False

    def uci(self):
        base = self.getRankFile(self.start_row, self.start_col) + self.getRankFile(self.end_row, self.end_col)
        return base + self.promotion_piece.lower() if self.is_pawn_promotion else base

    def getChessNotation(self):
        if self.is_pawn_promotion:
            if self.is_capture:
                return (
                    self.getRankFile(self.start_row, self.start_col)[0]
                    + "x"
                    + self.getRankFile(self.end_row, self.end_col)
                    + "="
                    + self.promotion_piece
                )
            return self.getRankFile(self.end_row, self.end_col) + "=" + self.promotion_piece
        if self.is_castle_move:
            return "0-0-0" if self.end_col == 2 else "0-0"
        if self.is_enpassant_move:
            return self.getRankFile(self.start_row, self.start_col)[0] + "x" + self.getRankFile(self.end_row, self.end_col)
        if self.piece_captured != "--":
            if self.piece_moved[1] == "p":
                return self.getRankFile(self.start_row, self.start_col)[0] + "x" + self.getRankFile(self.end_row, self.end_col)
            return self.piece_moved[1] + "x" + self.getRankFile(self.end_row, self.end_col)
        if self.piece_moved[1] == "p":
            return self.getRankFile(self.end_row, self.end_col)
        return self.piece_moved[1] + self.getRankFile(self.end_row, self.end_col)

    def getRankFile(self, row, col):
        return self.cols_to_files[col] + self.rows_to_ranks[row]

    def __str__(self):
        return self.getChessNotation()


def resolvePlayerMove(start_sq, end_sq, board, valid_moves):
    """
    Matches a human move, supporting all standard & intuitive castling gestures:
      1. King -> 2 squares (e1->g1 / e1->c1)
      2. King -> Rook (e1->h1 / e1->a1) or Queenside overshoot (e1->b1)
      3. Rook -> King (h1->e1 / a1->e1)
    """
    candidate = Move(start_sq, end_sq, board)
    for m in valid_moves:
        if m == candidate:
            return m

    piece = board[start_sq[0]][start_sq[1]]
    target = board[end_sq[0]][end_sq[1]]
    row = start_sq[0]

    # King clicked/dragged onto own Rook (or queenside b-file)
    if piece != "--" and piece[1] == "K" and row == end_sq[0]:
        if end_sq[1] == 7:
            castle_cand = Move(start_sq, (row, start_sq[1] + 2), board)
            for m in valid_moves:
                if m == castle_cand and m.is_castle_move:
                    return m
        elif end_sq[1] in (0, 1):
            castle_cand = Move(start_sq, (row, start_sq[1] - 2), board)
            for m in valid_moves:
                if m == castle_cand and m.is_castle_move:
                    return m

    # Own Rook clicked/dragged onto own King
    if piece != "--" and target != "--" and piece[1] == "R" and target[1] == "K" and piece[0] == target[0] and row == end_sq[0]:
        king_col = end_sq[1]
        if start_sq[1] == 7:
            castle_cand = Move((row, king_col), (row, king_col + 2), board)
            for m in valid_moves:
                if m == castle_cand and m.is_castle_move:
                    return m
        elif start_sq[1] == 0:
            castle_cand = Move((row, king_col), (row, king_col - 2), board)
            for m in valid_moves:
                if m == castle_cand and m.is_castle_move:
                    return m

    return None


def exportPGN(move_log, white_name="White", black_name="Black", result="*"):
    """Exports the current game's move history as an international standard PGN string."""
    import datetime

    date_str = datetime.date.today().strftime("%Y.%m.%d")
    headers = [
        '[Event "DeepSquare Master Match"]',
        '[Site "DeepSquare Local"]',
        f'[Date "{date_str}"]',
        f'[White "{white_name}"]',
        f'[Black "{black_name}"]',
        f'[Result "{result}"]',
    ]
    tokens = []
    for i in range(0, len(move_log), 2):
        w_str = move_log[i].getChessNotation()
        if i + 1 < len(move_log):
            b_str = move_log[i + 1].getChessNotation()
            tokens.append(f"{i // 2 + 1}. {w_str} {b_str}")
        else:
            tokens.append(f"{i // 2 + 1}. {w_str}")
    tokens.append(result)
    return "\n".join(headers) + "\n\n" + " ".join(tokens) + "\n"

