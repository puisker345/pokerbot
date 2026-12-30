"""GamesGone poker bot: corrected 9f portfolio edition.

Standard-library Agent for the supplied fixed-stack Hold'em tournament interface.
Uses smoothed opponent statistics, conditioned Monte Carlo equity and heuristic EV.
The exhausted-range fallback now deals distinct cards. This is a later correction,
not a verified final tournament submission. Runtime compliance is not guaranteed.
Original source and version notes are preserved under history/originals.
See docs/PROJECT_HISTORY.md for source history and later changes.
"""

import gc
import json
import random
import time
import zlib

gc.disable()
FIXED_ITERS = 0  # tests set this for exact reproducibility; 0 = time-budgeted (live)
U_ALLIN, U_NOSTACKOFF, U_BLUFF50 = 1, 0, 0
U_TIGHTCALL, TIGHT_MARGIN = 1, 0.16
U_PAIRCAP, PAIRCAP_MARGIN = 1, 0.10
U_RIVCHK, RIV_EQ = 1, 0.80  # V5.5 (R): river, checked to us: no thin value bets / out-of-position bluffs (real-hand showdown data)
U_OOPCHK, OOP_FLOP_EQ, OOP_TURN_EQ = 0, 0.50, 0.40  # V5.5 (O): out of position with no made hand, do not bet flop/turn (field raises 30%, folds 25%)
PF_CALL_ADD = 0.0   # extra margin on non-all-in preflop calls of a raise
PF_LIMP = 1         # limp-behind / SB complete rules
BLUFF_RAISE = 0     # heads-up bluff raise vs folders
CALL_M = 0.03       # general postflop call margin
AIR_CALL_ADD = 0.0  # extra call margin with no made hand on flop/turn
A_LOOSE, A_MID, A_TIGHT = 0.025, 0.05, 0.08  # preflop all-in call margins by shover type
R_LOOSE_EQ, R_LOOSE_FOLD, R_LOOSE_VPIP = 0.60, 0.30, 0.55   # (R) vs opponents who pay off (fold rate below / VPIP above): lower river threshold
U_WEAKPAIR, WP_SIZE, WP_FLOP, WP_TURN, WP_RIVER, WP_MAXVPIP, WP_MULTI = 1, 0.66, 1, 1, 0, 0.55, 1   # (W) fold a pair below top pair to a bet of >= WP_SIZE x pot
TIGHT_VPIP, TIGHT_SIZE = 0.40, 0.5   # unit H scope: bettor VPIP at most / bet at least this fraction of pot
PAIR_M = 0.03        # one-pair call margin vs non-maniacs when not committing
FLOP_OB_SIZE, FLOP_OB_M = 9.0, 0.0   # flop: one pair facing a bet >= SIZE x pot needs this margin
BIG_FRAC = 0.8       # bet >= this fraction of pot on turn/river => model bettor as two pair+
U_CALLERCHK, CALLERCHK_MAXVPIP = 1, 0.55  # A1 (Sun 05:05): caller heads-up flop, check air; not vs maniacs (VPIP > 0.55: checking surrenders to their c-bets)
# ---- MASTER units. Set all five to 0 and the bot plays exactly as V8.
S3_MAXVPIP = 0.55
U_3BET = 1      # (S3) from scratch bot: value 3-bet the top of our range vs the opener's observed width, blocker 3-bets vs observed 3-bet folders
U_TINY = 1      # (B1) vs a seat whose bets are mostly under a quarter pot (WBot-like): raise those bets for value with top pair or better
U_MANIAC = 0    # (B2) vs a seat with VPIP > 0.55: treat his bets as wider and call down a made hand 5 points lighter
U_STATION = 1   # (B3) river, checked to us, two pair+ and equity >= 0.85 vs seats that rarely fold: add a 1.5x pot bet size
U_MWTIGHT = 0   # (A2) 3+ players, flop/turn, below top pair, no strong draw: extra call margin. OFF: value it by exact replay first
MW_MARGIN = 0.05
B_MIN_HANDS = 40          # hands seen on a seat before any Base B counter may fire
B_BUDGET_BB = 40.0        # loss budget per seat per counter (big blinds, net over hands where it fired); spent => counter off for that seat
TINY_FRAC, TINY_MIN_BETS, TINY_SHARE = 0.25, 12, 0.5
S3_BLOCKERS = frozenset(("A5s", "A4s", "A3s", "A2s", "KTs", "K9s", "QTs", "A9s", "KJo", "AJo", "ATo"))
FIRES = {"3bet_value": 0, "3bet_bluff": 0, "tiny": 0, "maniac": 0, "station": 0, "mw": 0}  # diagnostics only
U_PFTIGHT, PFTIGHT_RR = 1, 0.12
U_PFLIVE = 1  # V9e: count live earlier preflop raisers when facing a raise
U_3BET_BLUFF = 0  # V9d (Sun 09:50): blocker 3-bets off. Sunday r8-10: 24 fired, -116 bb; two stacks lost calling the 4-bet afterwards (K9s, A4s); field fold-to-3-bet falling
U_NOLEAD = 1  # V5.4 (K): after an opponent raised our bet on an earlier postflop street, check one pair on turn/river
U_RAISEDPAIR = 1

RANKS = "23456789TJQKA"
SUITS = "cdhs"
PRE = json.loads('{"AA":[0.851,0.7358,0.635,0.4851,0.389],"AKs":[0.6853,0.5001,0.4021,0.3021,0.2508],"AKo":[0.6628,0.4801,0.3802,0.2867,0.2154],"AQs":[0.6607,0.4839,0.4025,0.2984,0.2364],"AQo":[0.652,0.4686,0.366,0.2629,0.1995],"AJs":[0.657,0.4966,0.3774,0.2712,0.213],"AJo":[0.6359,0.4544,0.3604,0.2425,0.1879],"ATs":[0.6416,0.4859,0.38,0.2677,0.2219],"ATo":[0.6324,0.4422,0.3354,0.2287,0.1659],"A9s":[0.6181,0.4482,0.344,0.2487,0.1959],"A9o":[0.6139,0.4066,0.3153,0.202,0.1434],"A8s":[0.6161,0.4361,0.3352,0.2313,0.1811],"A8o":[0.5946,0.4045,0.2937,0.1893,0.1439],"A7s":[0.6111,0.4273,0.3245,0.2178,0.1779],"A7o":[0.5903,0.3943,0.2774,0.184,0.1311],"A6s":[0.6093,0.3998,0.3143,0.2155,0.1698],"A6o":[0.5873,0.381,0.2743,0.1769,0.123],"A5s":[0.6028,0.4252,0.3154,0.2251,0.1727],"A5o":[0.567,0.3777,0.2726,0.1854,0.1369],"A4s":[0.5915,0.4064,0.3022,0.2141,0.1791],"A4o":[0.554,0.3684,0.2615,0.1744,0.1342],"A3s":[0.5857,0.3911,0.2887,0.2153,0.169],"A3o":[0.5481,0.3739,0.2657,0.169,0.1314],"A2s":[0.5694,0.3841,0.3031,0.2075,0.1629],"A2o":[0.5535,0.3569,0.2583,0.1677,0.1165],"KK":[0.8214,0.6789,0.5834,0.4362,0.3262],"KQs":[0.6388,0.4779,0.3831,0.2778,0.2347],"KQo":[0.604,0.4449,0.3459,0.2466,0.1913],"KJs":[0.6291,0.4584,0.3716,0.2629,0.2234],"KJo":[0.5972,0.4116,0.3348,0.2321,0.1788],"KTs":[0.6237,0.4478,0.3569,0.2505,0.1936],"KTo":[0.605,0.4244,0.3166,0.2359,0.1728],"K9s":[0.6086,0.4135,0.3215,0.227,0.1758],"K9o":[0.5712,0.391,0.2837,0.2035,0.1322],"K8s":[0.5867,0.4064,0.3037,0.214,0.1777],"K8o":[0.5522,0.3722,0.2706,0.1764,0.1159],"K7s":[0.5848,0.388,0.3035,0.1999,0.1595],"K7o":[0.5612,0.3573,0.2631,0.166,0.1098],"K6s":[0.5625,0.3903,0.3029,0.2057,0.1498],"K6o":[0.5381,0.3493,0.2529,0.1651,0.1019],"K5s":[0.5631,0.3753,0.2858,0.1995,0.1449],"K5o":[0.5269,0.3403,0.2534,0.1509,0.1061],"K4s":[0.5573,0.3549,0.2727,0.1823,0.1524],"K4o":[0.5213,0.3268,0.2422,0.1509,0.1119],"K3s":[0.5492,0.3639,0.2681,0.1817,0.1508],"K3o":[0.512,0.3201,0.223,0.1376,0.1003],"K2s":[0.5445,0.3487,0.2619,0.1805,0.1413],"K2o":[0.5013,0.3023,0.2183,0.148,0.1012],"QQ":[0.8092,0.648,0.5324,0.3762,0.2814],"QJs":[0.599,0.4468,0.3555,0.2643,0.2087],"QJo":[0.5824,0.4173,0.3214,0.2319,0.1675],"QTs":[0.5959,0.4261,0.3408,0.2487,0.197],"QTo":[0.5746,0.394,0.3112,0.2147,0.1632],"Q9s":[0.5807,0.389,0.315,0.2195,0.1758],"Q9o":[0.541,0.3652,0.2859,0.1777,0.1363],"Q8s":[0.5843,0.3847,0.3015,0.2114,0.1625],"Q8o":[0.5381,0.3481,0.2631,0.1719,0.1218],"Q7s":[0.5377,0.3675,0.2722,0.1956,0.1473],"Q7o":[0.5216,0.3409,0.2462,0.1559,0.0986],"Q6s":[0.5339,0.3573,0.2812,0.1877,0.144],"Q6o":[0.5041,0.3197,0.2285,0.1407,0.1037],"Q5s":[0.5265,0.3512,0.2631,0.1814,0.1382],"Q5o":[0.5007,0.3033,0.2226,0.1371,0.0987],"Q4s":[0.516,0.3343,0.2594,0.185,0.1359],"Q4o":[0.496,0.3043,0.2124,0.1318,0.0933],"Q3s":[0.508,0.3379,0.2445,0.1703,0.1358],"Q3o":[0.4861,0.291,0.2071,0.1257,0.0922],"Q2s":[0.491,0.3266,0.2375,0.1653,0.1318],"Q2o":[0.4699,0.2719,0.2006,0.1275,0.083],"JJ":[0.774,0.6029,0.4953,0.3286,0.2423],"JTs":[0.5647,0.4166,0.3388,0.2519,0.2039],"JTo":[0.5473,0.3956,0.3052,0.2178,0.1608],"J9s":[0.5666,0.3892,0.3117,0.2238,0.1818],"J9o":[0.5321,0.3649,0.2871,0.1807,0.135],"J8s":[0.5297,0.3735,0.2867,0.2078,0.1547],"J8o":[0.5126,0.3338,0.2587,0.1669,0.1153],"J7s":[0.5224,0.3389,0.2818,0.187,0.1452],"J7o":[0.5028,0.3106,0.2311,0.1556,0.1048],"J6s":[0.5079,0.326,0.2498,0.1728,0.1315],"J6o":[0.4709,0.299,0.2155,0.1342,0.0937],"J5s":[0.4948,0.3264,0.2568,0.1577,0.1277],"J5o":[0.4749,0.2953,0.1975,0.1264,0.0879],"J4s":[0.489,0.3229,0.2272,0.1581,0.1294],"J4o":[0.4535,0.28,0.2006,0.1142,0.0889],"J3s":[0.4804,0.3081,0.2377,0.154,0.1331],"J3o":[0.4545,0.2737,0.1961,0.1094,0.086],"J2s":[0.4891,0.3067,0.2363,0.157,0.1186],"J2o":[0.4469,0.2787,0.1873,0.1116,0.0882],"TT":[0.7642,0.5678,0.4474,0.3014,0.2272],"T9s":[0.5408,0.3925,0.3048,0.2261,0.1779],"T9o":[0.5027,0.3475,0.2821,0.1936,0.1306],"T8s":[0.5306,0.376,0.2917,0.2072,0.1567],"T8o":[0.5075,0.3482,0.2509,0.1732,0.1164],"T7s":[0.5134,0.3448,0.2544,0.1948,0.1418],"T7o":[0.4816,0.3159,0.2335,0.1485,0.1082],"T6s":[0.4953,0.323,0.2438,0.1707,0.1375],"T6o":[0.4645,0.2996,0.215,0.1366,0.0889],"T5s":[0.4692,0.3036,0.2295,0.1661,0.1183],"T5o":[0.4438,0.2616,0.1922,0.1214,0.0795],"T4s":[0.4606,0.3002,0.2324,0.1544,0.1272],"T4o":[0.431,0.2763,0.1883,0.1123,0.0787],"T3s":[0.4545,0.2923,0.2218,0.1509,0.1192],"T3o":[0.4323,0.2584,0.1856,0.1106,0.0828],"T2s":[0.4488,0.2843,0.2115,0.1523,0.1212],"T2o":[0.4205,0.258,0.1785,0.1074,0.072],"99":[0.7176,0.5333,0.4204,0.2708,0.1878],"98s":[0.5079,0.3687,0.2857,0.1972,0.1649],"98o":[0.4673,0.3243,0.2472,0.162,0.1305],"97s":[0.4956,0.3423,0.2625,0.1821,0.1457],"97o":[0.4681,0.3106,0.231,0.1522,0.1038],"96s":[0.4817,0.319,0.2515,0.1687,0.1378],"96o":[0.4353,0.2826,0.2141,0.131,0.0927],"95s":[0.4675,0.2989,0.2372,0.162,0.124],"95o":[0.4332,0.2653,0.1991,0.1196,0.0872],"94s":[0.436,0.2806,0.2059,0.1406,0.1064],"94o":[0.4128,0.2386,0.1762,0.1066,0.079],"93s":[0.4373,0.2834,0.2172,0.1433,0.1106],"93o":[0.397,0.2384,0.1677,0.0932,0.0754],"92s":[0.428,0.2728,0.2123,0.1308,0.106],"92o":[0.3958,0.2403,0.1602,0.0945,0.0744],"88":[0.6861,0.5039,0.3764,0.2361,0.1791],"87s":[0.4825,0.3365,0.2683,0.18,0.1502],"87o":[0.4427,0.3047,0.2231,0.144,0.1165],"86s":[0.4811,0.3166,0.235,0.1898,0.1395],"86o":[0.4391,0.278,0.2135,0.138,0.1087],"85s":[0.435,0.3026,0.2233,0.1519,0.1327],"85o":[0.4104,0.2678,0.1908,0.1217,0.09],"84s":[0.4211,0.2883,0.2142,0.1507,0.1223],"84o":[0.3853,0.24,0.1807,0.101,0.0789],"83s":[0.404,0.257,0.1979,0.1371,0.1007],"83o":[0.3808,0.223,0.1567,0.095,0.0709],"82s":[0.4173,0.2615,0.1995,0.1308,0.1043],"82o":[0.3785,0.2094,0.1545,0.0901,0.0607],"77":[0.6654,0.4612,0.3498,0.2203,0.1719],"76s":[0.4528,0.3327,0.2512,0.1745,0.1512],"76o":[0.4233,0.2881,0.2122,0.1334,0.1059],"75s":[0.4307,0.298,0.2292,0.1638,0.1455],"75o":[0.4052,0.2733,0.2064,0.1204,0.0972],"74s":[0.4097,0.2773,0.2125,0.1522,0.123],"74o":[0.3955,0.2423,0.181,0.107,0.0908],"73s":[0.3974,0.2641,0.1973,0.138,0.1093],"73o":[0.363,0.223,0.1617,0.0941,0.0719],"72s":[0.3839,0.2399,0.1898,0.1289,0.1024],"72o":[0.3472,0.2053,0.1423,0.092,0.0648],"66":[0.6345,0.424,0.3172,0.1922,0.1523],"65s":[0.4245,0.3058,0.2372,0.1691,0.132],"65o":[0.3966,0.2669,0.1955,0.1318,0.1057],"64s":[0.4061,0.2873,0.231,0.1641,0.1422],"64o":[0.3701,0.2504,0.1731,0.1195,0.091],"63s":[0.3944,0.2731,0.2097,0.1475,0.1135],"63o":[0.3664,0.2296,0.1558,0.1017,0.0756],"62s":[0.3889,0.2595,0.1853,0.1313,0.0961],"62o":[0.3368,0.2092,0.1465,0.093,0.0626],"55":[0.6185,0.4041,0.2828,0.1856,0.1442],"54s":[0.4266,0.3004,0.2263,0.1624,0.1257],"54o":[0.3798,0.2584,0.1839,0.1197,0.1014],"53s":[0.3919,0.2637,0.2183,0.1524,0.1245],"53o":[0.3701,0.2326,0.1703,0.1153,0.084],"52s":[0.3832,0.2449,0.1983,0.1382,0.1196],"52o":[0.3389,0.2196,0.1582,0.0939,0.0725],"44":[0.5742,0.3751,0.2623,0.1738,0.1458],"43s":[0.3914,0.2676,0.2061,0.1475,0.1239],"43o":[0.3495,0.2205,0.1613,0.1052,0.0828],"42s":[0.3755,0.2435,0.187,0.135,0.1107],"42o":[0.3453,0.2062,0.1502,0.0999,0.0745],"33":[0.5297,0.3302,0.2377,0.1646,0.133],"32s":[0.3601,0.242,0.1687,0.1446,0.1072],"32o":[0.3283,0.1952,0.1424,0.0863,0.0691],"22":[0.5015,0.3097,0.2222,0.1595,0.1373]}')  # key -> [eq vs 1, 2, 3, 5, 7 random opponents]
PRE_K = (1, 2, 3, 5, 7)
RANGE = json.loads('{"22":[0.289,0.396,0.435,0.481,0.462,0.497],"32o":[0.182,0.244,0.303,0.277,0.355,0.343],"32s":[0.205,0.292,0.326,0.279,0.355,0.334],"33":[0.293,0.386,0.442,0.504,0.525,0.547],"42o":[0.195,0.241,0.275,0.292,0.296,0.325],"42s":[0.232,0.309,0.337,0.293,0.356,0.374],"43o":[0.201,0.317,0.31,0.336,0.28,0.367],"43s":[0.271,0.323,0.317,0.364,0.384,0.397],"44":[0.268,0.427,0.454,0.505,0.487,0.606],"52o":[0.223,0.268,0.29,0.32,0.309,0.33],"52s":[0.245,0.292,0.318,0.36,0.336,0.398],"53o":[0.243,0.26,0.305,0.363,0.344,0.35],"53s":[0.239,0.334,0.337,0.358,0.326,0.365],"54o":[0.248,0.281,0.309,0.319,0.302,0.387],"54s":[0.294,0.347,0.36,0.389,0.377,0.408],"55":[0.291,0.418,0.483,0.542,0.573,0.562],"62o":[0.196,0.314,0.275,0.304,0.317,0.31],"62s":[0.227,0.287,0.315,0.324,0.339,0.4],"63o":[0.212,0.275,0.297,0.337,0.352,0.356],"63s":[0.224,0.286,0.357,0.35,0.371,0.381],"64o":[0.262,0.3,0.299,0.389,0.345,0.389],"64s":[0.262,0.316,0.377,0.375,0.368,0.416],"65o":[0.228,0.327,0.315,0.345,0.355,0.413],"65s":[0.26,0.3,0.368,0.387,0.384,0.431],"66":[0.315,0.426,0.519,0.565,0.537,0.598],"72o":[0.182,0.275,0.277,0.293,0.29,0.355],"72s":[0.191,0.257,0.318,0.287,0.338,0.375],"73o":[0.172,0.263,0.288,0.31,0.301,0.361],"73s":[0.226,0.292,0.305,0.338,0.36,0.411],"74o":[0.212,0.3,0.32,0.32,0.316,0.355],"74s":[0.255,0.294,0.354,0.362,0.38,0.425],"75o":[0.195,0.298,0.341,0.328,0.339,0.429],"75s":[0.291,0.313,0.318,0.418,0.356,0.466],"76o":[0.231,0.323,0.381,0.362,0.35,0.406],"76s":[0.281,0.32,0.364,0.371,0.381,0.438],"77":[0.314,0.443,0.534,0.524,0.572,0.672],"82o":[0.202,0.274,0.284,0.291,0.289,0.375],"82s":[0.22,0.302,0.3,0.321,0.327,0.393],"83o":[0.192,0.264,0.266,0.339,0.324,0.387],"83s":[0.2,0.28,0.302,0.323,0.329,0.436],"84o":[0.212,0.265,0.299,0.34,0.322,0.411],"84s":[0.275,0.319,0.329,0.369,0.365,0.447],"85o":[0.222,0.291,0.316,0.379,0.327,0.435],"85s":[0.286,0.333,0.362,0.341,0.36,0.43],"86o":[0.231,0.281,0.286,0.353,0.35,0.409],"86s":[0.283,0.345,0.335,0.384,0.374,0.476],"87o":[0.231,0.26,0.324,0.366,0.355,0.43],"87s":[0.255,0.297,0.367,0.422,0.381,0.467],"88":[0.343,0.468,0.539,0.557,0.592,0.684],"92o":[0.185,0.269,0.288,0.321,0.3,0.385],"92s":[0.242,0.277,0.362,0.308,0.362,0.402],"93o":[0.203,0.298,0.28,0.303,0.307,0.433],"93s":[0.248,0.316,0.326,0.368,0.363,0.46],"94o":[0.195,0.309,0.301,0.319,0.332,0.41],"94s":[0.221,0.303,0.33,0.339,0.405,0.407],"95o":[0.209,0.272,0.278,0.314,0.337,0.434],"95s":[0.286,0.32,0.351,0.39,0.36,0.438],"96o":[0.253,0.291,0.347,0.349,0.356,0.455],"96s":[0.265,0.321,0.343,0.361,0.364,0.461],"97o":[0.247,0.272,0.348,0.371,0.345,0.438],"97s":[0.279,0.331,0.365,0.408,0.409,0.488],"98o":[0.268,0.309,0.361,0.356,0.402,0.5],"98s":[0.297,0.329,0.372,0.369,0.469,0.56],"99":[0.42,0.521,0.538,0.614,0.666,0.721],"A2o":[0.297,0.345,0.39,0.459,0.502,0.567],"A2s":[0.359,0.348,0.44,0.466,0.506,0.595],"A3o":[0.288,0.332,0.397,0.475,0.482,0.549],"A3s":[0.321,0.372,0.439,0.537,0.557,0.592],"A4o":[0.248,0.34,0.386,0.435,0.543,0.576],"A4s":[0.3,0.349,0.437,0.49,0.558,0.584],"A5o":[0.319,0.388,0.438,0.443,0.535,0.571],"A5s":[0.304,0.348,0.418,0.464,0.521,0.572],"A6o":[0.271,0.361,0.391,0.514,0.529,0.577],"A6s":[0.322,0.389,0.439,0.513,0.556,0.617],"A7o":[0.294,0.35,0.383,0.52,0.516,0.545],"A7s":[0.339,0.383,0.415,0.543,0.575,0.638],"A8o":[0.276,0.363,0.417,0.538,0.59,0.593],"A8s":[0.345,0.37,0.455,0.557,0.568,0.606],"A9o":[0.294,0.343,0.452,0.539,0.535,0.634],"A9s":[0.342,0.446,0.544,0.54,0.581,0.633],"AA":[0.831,0.869,0.873,0.836,0.839,0.84],"AJo":[0.385,0.43,0.537,0.588,0.603,0.599],"AJs":[0.375,0.457,0.609,0.601,0.65,0.669],"AKo":[0.496,0.555,0.646,0.63,0.644,0.658],"AKs":[0.528,0.549,0.651,0.663,0.689,0.713],"AQo":[0.412,0.499,0.55,0.626,0.635,0.637],"AQs":[0.507,0.5,0.598,0.648,0.65,0.668],"ATo":[0.356,0.38,0.501,0.558,0.587,0.651],"ATs":[0.318,0.416,0.517,0.598,0.643,0.632],"J2o":[0.219,0.265,0.295,0.294,0.379,0.418],"J2s":[0.244,0.296,0.347,0.398,0.354,0.499],"J3o":[0.228,0.264,0.299,0.301,0.289,0.427],"J3s":[0.276,0.304,0.36,0.321,0.378,0.492],"J4o":[0.209,0.262,0.345,0.303,0.366,0.46],"J4s":[0.223,0.356,0.365,0.349,0.388,0.515],"J5o":[0.245,0.245,0.308,0.311,0.374,0.481],"J5s":[0.271,0.28,0.374,0.377,0.351,0.509],"J6o":[0.254,0.264,0.272,0.324,0.328,0.459],"J6s":[0.262,0.295,0.328,0.327,0.364,0.481],"J7o":[0.249,0.267,0.295,0.358,0.407,0.477],"J7s":[0.264,0.347,0.365,0.386,0.438,0.512],"J8o":[0.238,0.3,0.34,0.36,0.417,0.494],"J8s":[0.294,0.395,0.349,0.41,0.424,0.516],"J9o":[0.26,0.34,0.373,0.38,0.425,0.541],"J9s":[0.309,0.381,0.401,0.389,0.438,0.55],"JJ":[0.543,0.558,0.657,0.691,0.737,0.771],"JTo":[0.326,0.326,0.358,0.394,0.459,0.578],"JTs":[0.364,0.36,0.39,0.431,0.457,0.568],"K2o":[0.235,0.278,0.318,0.36,0.392,0.517],"K2s":[0.329,0.293,0.355,0.383,0.441,0.521],"K3o":[0.257,0.287,0.327,0.355,0.424,0.522],"K3s":[0.309,0.341,0.346,0.388,0.463,0.571],"K4o":[0.258,0.254,0.32,0.402,0.41,0.492],"K4s":[0.286,0.339,0.354,0.424,0.48,0.518],"K5o":[0.263,0.294,0.315,0.374,0.41,0.542],"K5s":[0.311,0.324,0.387,0.416,0.485,0.556],"K6o":[0.246,0.26,0.341,0.366,0.457,0.53],"K6s":[0.299,0.315,0.374,0.414,0.461,0.536],"K7o":[0.29,0.301,0.372,0.381,0.454,0.532],"K7s":[0.356,0.333,0.346,0.411,0.47,0.601],"K8o":[0.264,0.291,0.33,0.413,0.47,0.6],"K8s":[0.326,0.334,0.385,0.459,0.509,0.583],"K9o":[0.297,0.329,0.368,0.443,0.479,0.562],"K9s":[0.346,0.354,0.358,0.46,0.545,0.602],"KJo":[0.345,0.365,0.451,0.468,0.524,0.568],"KJs":[0.372,0.377,0.466,0.526,0.58,0.587],"KK":[0.699,0.738,0.756,0.788,0.794,0.819],"KQo":[0.335,0.414,0.463,0.528,0.576,0.606],"KQs":[0.418,0.427,0.468,0.51,0.559,0.632],"KTo":[0.303,0.358,0.384,0.488,0.514,0.574],"KTs":[0.348,0.369,0.397,0.463,0.549,0.64],"Q2o":[0.268,0.247,0.251,0.31,0.368,0.455],"Q2s":[0.257,0.288,0.315,0.382,0.427,0.476],"Q3o":[0.26,0.267,0.305,0.337,0.372,0.472],"Q3s":[0.271,0.306,0.302,0.426,0.39,0.518],"Q4o":[0.29,0.309,0.286,0.349,0.353,0.491],"Q4s":[0.289,0.323,0.332,0.347,0.417,0.547],"Q5o":[0.259,0.309,0.3,0.339,0.407,0.501],"Q5s":[0.276,0.348,0.358,0.388,0.393,0.482],"Q6o":[0.259,0.284,0.322,0.354,0.381,0.513],"Q6s":[0.289,0.342,0.347,0.382,0.444,0.553],"Q7o":[0.242,0.278,0.294,0.381,0.336,0.513],"Q7s":[0.257,0.318,0.39,0.402,0.485,0.578],"Q8o":[0.304,0.306,0.311,0.382,0.418,0.538],"Q8s":[0.324,0.349,0.339,0.387,0.462,0.548],"Q9o":[0.303,0.349,0.347,0.39,0.465,0.553],"Q9s":[0.376,0.305,0.424,0.438,0.509,0.587],"QJo":[0.316,0.322,0.379,0.471,0.5,0.514],"QJs":[0.334,0.34,0.415,0.454,0.531,0.626],"QQ":[0.622,0.663,0.688,0.73,0.754,0.789],"QTo":[0.316,0.317,0.368,0.436,0.465,0.567],"QTs":[0.337,0.342,0.419,0.454,0.484,0.567],"T2o":[0.192,0.238,0.271,0.315,0.322,0.405],"T2s":[0.237,0.286,0.344,0.325,0.314,0.483],"T3o":[0.234,0.25,0.277,0.305,0.294,0.448],"T3s":[0.284,0.28,0.312,0.34,0.327,0.448],"T4o":[0.233,0.239,0.294,0.331,0.35,0.401],"T4s":[0.244,0.353,0.329,0.374,0.352,0.45],"T5o":[0.243,0.295,0.289,0.342,0.339,0.435],"T5s":[0.27,0.303,0.337,0.382,0.382,0.487],"T6o":[0.268,0.272,0.287,0.323,0.326,0.473],"T6s":[0.281,0.309,0.378,0.351,0.406,0.501],"T7o":[0.287,0.288,0.297,0.332,0.374,0.485],"T7s":[0.31,0.302,0.34,0.395,0.418,0.503],"T8o":[0.276,0.284,0.366,0.345,0.407,0.499],"T8s":[0.298,0.374,0.339,0.377,0.443,0.543],"T9o":[0.29,0.301,0.356,0.337,0.383,0.523],"T9s":[0.314,0.344,0.42,0.382,0.413,0.568],"TT":[0.45,0.504,0.591,0.588,0.669,0.741]}')  # key -> eq heads-up vs top 5/10/20/35/50/100% ranges
RANGE_P = (0.05, 0.10, 0.20, 0.35, 0.50, 1.0)
PCT = {'AA': 0.004525, 'KK': 0.00905, 'QQ': 0.013575, 'JJ': 0.0181, 'TT': 0.022624, '99': 0.027149, 'AKs': 0.030166, 'AQs': 0.033183, 'AKo': 0.042232, 'KQs': 0.045249, 'AJs': 0.048265, 'ATs': 0.051282, '88': 0.055807, 'KJs': 0.058824, 'AQo': 0.067873, 'KTs': 0.07089, 'QJs': 0.073906, 'AJo': 0.082956, 'KQo': 0.092006, '77': 0.096531, 'QTs': 0.099548, 'A9s': 0.102564, 'JTs': 0.105581, 'ATo': 0.11463, 'KJo': 0.12368, 'A8s': 0.126697, 'K9s': 0.129713, 'QJo': 0.138763, 'KTo': 0.147813, 'A7s': 0.15083, 'Q9s': 0.153846, 'QTo': 0.162896, 'A5s': 0.165913, 'A6s': 0.168929, 'T9s': 0.171946, 'J9s': 0.174962, 'A4s': 0.177979, 'A9o': 0.187029, '66': 0.191554, 'K8s': 0.19457, 'JTo': 0.20362, 'A3s': 0.206637, 'Q8s': 0.209653, 'K7s': 0.21267, 'A8o': 0.221719, 'K9o': 0.230769, 'A2s': 0.233786, 'T8s': 0.236802, 'A7o': 0.245852, '55': 0.250377, 'K6s': 0.253394, '98s': 0.25641, 'K5s': 0.259427, 'Q9o': 0.268477, 'A5o': 0.277526, 'J8s': 0.280543, 'Q7s': 0.28356, 'T9o': 0.292609, 'K4s': 0.295626, 'J9o': 0.304676, 'A6o': 0.313725, 'A3o': 0.322775, 'Q6s': 0.325792, 'J7s': 0.328808, '97s': 0.331825, 'A4o': 0.340875, 'T7s': 0.343891, 'K3s': 0.346908, 'K2s': 0.349925, '87s': 0.352941, 'K8o': 0.361991, '44': 0.366516, 'Q8o': 0.375566, 'K7o': 0.384615, 'Q5s': 0.387632, 'T8o': 0.396682, 'J8o': 0.405732, 'J6s': 0.408748, 'Q4s': 0.411765, 'A2o': 0.420814, 'K6o': 0.429864, '76s': 0.432881, 'Q3s': 0.435897, '98o': 0.444947, '96s': 0.447964, '86s': 0.45098, 'T6s': 0.453997, 'J5s': 0.457014, 'Q2s': 0.46003, 'Q7o': 0.46908, 'K5o': 0.47813, 'K4o': 0.487179, '65s': 0.490196, 'J4s': 0.493213, 'T7o': 0.502262, 'J7o': 0.511312, '33': 0.515837, 'T5s': 0.518854, 'J3s': 0.52187, '75s': 0.524887, 'Q6o': 0.533937, '87o': 0.542986, '85s': 0.546003, '95s': 0.54902, '97o': 0.558069, 'J2s': 0.561086, 'T4s': 0.564103, 'K3o': 0.573152, '54s': 0.576169, 'Q5o': 0.585219, '64s': 0.588235, 'K2o': 0.597285, '74s': 0.600302, '22': 0.604827, 'T2s': 0.607843, 'T3s': 0.61086, 'Q4o': 0.61991, 'J6o': 0.628959, '76o': 0.638009, '94s': 0.641026, 'T6o': 0.650075, '84s': 0.653092, '86o': 0.662142, '96o': 0.671192, '53s': 0.674208, 'Q3o': 0.683258, '93s': 0.686275, '43s': 0.689291, 'J5o': 0.698341, '63s': 0.701357, '92s': 0.704374, '73s': 0.707391, 'Q2o': 0.71644, '65o': 0.72549, '85o': 0.73454, 'T5o': 0.74359, '83s': 0.746606, '75o': 0.755656, '52s': 0.758673, 'J4o': 0.767722, '95o': 0.776772, 'J3o': 0.785822, '82s': 0.788839, '54o': 0.797888, '42s': 0.800905, '62s': 0.803922, 'J2o': 0.812971, 'T4o': 0.822021, '32s': 0.825038, '72s': 0.828054, '64o': 0.837104, 'T3o': 0.846154, '74o': 0.855204, 'T2o': 0.864253, '84o': 0.873303, '94o': 0.882353, '53o': 0.891403, '63o': 0.900452, '93o': 0.909502, '43o': 0.918552, '73o': 0.927602, '92o': 0.936652, '83o': 0.945701, '52o': 0.954751, '82o': 0.963801, '42o': 0.972851, '62o': 0.9819, '72o': 0.99095, '32o': 1.0}  # from scratch bot: hand class -> share of hands at least this strong


def range_eq(key, share):
    row = RANGE[key]
    if share <= RANGE_P[0]:
        return row[0]
    for i in range(1, len(RANGE_P)):
        if share <= RANGE_P[i]:
            lo, hi = RANGE_P[i - 1], RANGE_P[i]
            w = (share - lo) / (hi - lo)
            return row[i - 1] * (1 - w) + row[i] * w
    return row[-1]


def board_cat(cards):
    """Hand category of a board alone. evaluate() crashes on 4-card two-pair / quad boards
    (no kicker left), which used to make the whole decision fall back to check/fold."""
    if len(cards) >= 5:
        return evaluate(cards)[0]
    cnt = {}
    for c in cards:
        cnt[c >> 2] = cnt.get(c >> 2, 0) + 1
    v = sorted(cnt.values(), reverse=True)
    if not v:
        return 0
    if v[0] == 4:
        return 7
    if v[0] == 3:
        return 3
    if v[0] == 2:
        return 2 if len(v) > 1 and v[1] == 2 else 1
    return 0

def made_label(hole, board):
    """S2.5' rule R3 helper: coarse made hand relative to the board (mirrors research/big_calls.made)."""
    c = evaluate(hole + board)[0]
    hr = sorted((x >> 2 for x in hole), reverse=True); br = sorted((x >> 2 for x in board), reverse=True)
    if c == 0:
        return "air"
    if c == 1:
        if len(set(br)) < len(br) and not (set(hr) & set(br)) and hr[0] != hr[1]:
            return "board-pair-only"
        if hr[0] == hr[1]:
            return "overpair" if hr[0] > br[0] else "underpair"
        p = max(r for r in hr if r in br)
        return "top-pair" if p == br[0] else ("second-pair" if p == br[1] else "weak-pair")
    if c == 2:
        if hr[0] != hr[1] and not (set(hr) & set(br)):
            return "board-pair-only"
        if hr[0] != hr[1] and hr[0] in br and hr[1] in br:
            return "two-pair(both hole)"
        return "two-pair(one hole)"
    return "strong"



def strong_draw(hole, board):
    """A1 helper: 4 to a flush using a hole card, or an open-ended straight draw using a hole card."""
    cards = hole + board
    for su in range(4):
        if sum(1 for c in cards if c & 3 == su) >= 4 and any(c & 3 == su for c in hole):
            return True
    rk = set(c >> 2 for c in cards); hr = set(c >> 2 for c in hole)
    for lo in range(0, 9):          # four in a row lo..lo+3, open at both ends (2345: ace or 6; TJQK: 9 or ace)
        run = set(range(lo, lo + 4))
        if run <= rk and hr & run:
            return True
    return False


def card_int(c):
    return RANKS.index(c[0]) * 4 + SUITS.index(c[1])


def class_key(c1, c2):
    a, b = c1 >> 2, c2 >> 2
    if a < b:
        a, b = b, a
    if a == b:
        return RANKS[a] + RANKS[b]
    return RANKS[a] + RANKS[b] + ("s" if (c1 & 3) == (c2 & 3) else "o")


def pre_eq(key, k):
    row = PRE[key]
    k = max(1, min(7, k))
    for idx, kk in enumerate(PRE_K):
        if kk == k:
            return row[idx]
        if kk > k:
            lo, hi = PRE_K[idx - 1], kk
            w = (k - lo) / (hi - lo)
            return row[idx - 1] * (1 - w) + row[idx] * w
    return row[-1]


# eq-vs-1 for every one of the 1326 combos, and the sorted list for range thresholds
COMBO_EQ = {}
for _a in range(52):
    for _b in range(_a + 1, 52):
        COMBO_EQ[(_a, _b)] = PRE[class_key(_a, _b)][0]
SORTED_EQ = sorted(COMBO_EQ.values())


def eq_threshold(vpip):
    """Equity-vs-1 cutoff so that the top `vpip` share of combos pass."""
    vpip = min(1.0, max(0.05, vpip))
    idx = int((1.0 - vpip) * (len(SORTED_EQ) - 1))
    return SORTED_EQ[idx]


def _straight_high(mask):
    m = (mask << 1) | (1 if mask & 4096 else 0)
    for top in range(13, 3, -1):
        if (m >> (top - 4)) & 31 == 31:
            return top - 1
    return -1


def evaluate(cards):
    counts = [0] * 13
    suits = [0, 0, 0, 0]
    smask = [0, 0, 0, 0]
    mask = 0
    for c in cards:
        r = c >> 2
        s = c & 3
        counts[r] += 1
        suits[s] += 1
        smask[s] |= 1 << r
        mask |= 1 << r
    flush = None
    for s in range(4):
        if suits[s] >= 5:
            sh = _straight_high(smask[s])
            if sh >= 0:
                return (8, sh)
            fm = smask[s]
            flush = tuple(r for r in range(12, -1, -1) if fm >> r & 1)[:5]
            break
    quad = trip = -1
    pairs = []
    singles = []
    for r in range(12, -1, -1):
        n = counts[r]
        if n == 4:
            quad = r
        elif n == 3:
            if trip < 0:
                trip = r
            else:
                pairs.append(r)
        elif n == 2:
            pairs.append(r)
        elif n == 1:
            singles.append(r)
    if quad >= 0:
        k = max([r for r in range(13) if counts[r] and r != quad])
        return (7, quad, k)
    if trip >= 0 and pairs:
        return (6, trip, pairs[0])
    if flush:
        return (5,) + flush
    sh = _straight_high(mask)
    if sh >= 0:
        return (4, sh)
    if trip >= 0:
        return (3, trip) + tuple(singles[:2])
    if len(pairs) >= 2:
        rest = [r for r in range(12, -1, -1) if counts[r] and r != pairs[0] and r != pairs[1]]
        return (2, pairs[0], pairs[1], rest[0])
    if pairs:
        return (1, pairs[0]) + tuple(singles[:3])
    return (0,) + tuple(singles[:5])


class Opp:
    __slots__ = ("hands", "vpip", "pfr", "post_aggr", "post_pass", "faced", "folded_to",
                 "pf_faced", "pf_reraise", "late_shown", "late_bluff",
                 "rfi_n", "rfi_d", "f3b_n", "f3b_d", "nbets", "ntiny", "spent")

    def __init__(self):
        self.hands = 0
        self.vpip = 0
        self.pfr = 0
        self.post_aggr = 0      # postflop bets/raises
        self.post_pass = 0      # postflop checks/calls
        self.faced = 0          # postflop times facing a bet
        self.folded_to = 0      # ...and folded
        self.pf_faced = 0       # preflop times acting facing a raise
        self.pf_reraise = 0     # ...and re-raised
        self.late_shown = 0     # turn/river bets later seen at showdown
        self.late_bluff = 0     # ...that held no made hand using a hole card
        self.rfi_n = [0, 0, 0]  # MASTER: raised first in from early / late (CO, BTN) / small blind
        self.rfi_d = [0, 0, 0]  # ...out of this many chances
        self.f3b_n = 0          # folded to a 3-bet after opening
        self.f3b_d = 0
        self.nbets = 0          # postflop first bets on a street
        self.ntiny = 0          # ...that were under TINY_FRAC of the pot
        self.spent = {}         # counter name -> big blinds lost (net) in hands where it fired

    def reraise_rate(self):
        return (self.pf_reraise + 0.5) / (self.pf_faced + 5.0)  # prior .1

    def vpip_rate(self):
        return (self.vpip + 2.0) / (self.hands + 5.0)       # prior ~0.4

    def pfr_rate(self):
        return (self.pfr + 1.0) / (self.hands + 6.0)        # prior ~0.17

    def aggr_rate(self):
        return (self.post_aggr + 1.0) / (self.post_aggr + self.post_pass + 4.0)  # prior .25

    def sd_bluff(self):
        return (self.late_bluff + 1.0) / (self.late_shown + 5.0)  # prior .2

    def fold_rate(self):
        return (self.folded_to + 2.0) / (self.faced + 5.0)  # prior .4

    def rfi_rate(self, b):
        return (self.rfi_n[b] + (0.17, 0.42, 0.50)[b] * 10.0) / (self.rfi_d[b] + 10.0)  # scratch's priors

    def f3b_rate(self):
        return (self.f3b_n + 0.62 * 8.0) / (self.f3b_d + 8.0)  # scratch's prior .62

    def tiny_bettor(self):
        return (self.hands >= B_MIN_HANDS and self.nbets >= TINY_MIN_BETS
                and self.ntiny > TINY_SHARE * self.nbets)

    def ok(self, unit):
        return self.spent.get(unit, 0.0) <= B_BUDGET_BB


class Agent:
    def __init__(self):
        self.rng = random.Random()
        self.opps = {}
        self.seat = 0
        self.n = 8
        self.used = 0.0           # seconds of thinking used this round
        self.speed = 1.0          # budget multiplier, drops if this machine is slow
        self.bank = 8.0           # stay well under the 10 s bank
        self.hand_no = 0
        self.cur_hand = None      # MASTER: per-hand bookkeeping for the loss budgets
        self.fired = set()        # (counter, seat) pairs that fired this hand
        self.my_hole = None
        self.btn = None
        self.bbsize = 20

    def on_table_start(self, info):
        self.seat = info.get("seat", 0)
        self.n = info.get("num_players", 8)
        self.total_hands = info.get("hands", 1000)

    def opp(self, s):
        o = self.opps.get(s)
        if o is None:
            o = self.opps[s] = Opp()
        return o

    # ------------------------------------------------------------ learning
    def on_hand_end(self, summary):
        try:
            hist = summary.get("history", [])
            seen = set()
            vp = set()
            pr = set()
            cur_street = None
            bet_open = False
            pf_raised = False
            for h in hist:
                s = h["seat"]
                a = h["action"]
                st = h["street"]
                seen.add(s)
                if st != cur_street:
                    cur_street = st
                    bet_open = False
                if st == "preflop":
                    if a in ("call", "raise"):
                        vp.add(s)
                    if s != self.seat and a in ("call", "raise", "fold") and pf_raised:
                        o = self.opp(s)
                        o.pf_faced += 1
                        if a == "raise":
                            o.pf_reraise += 1
                    if a == "raise":
                        pr.add(s)
                        pf_raised = True
                    continue
                if s == self.seat:
                    if a == "raise":
                        bet_open = True
                    continue
                o = self.opp(s)
                if bet_open:
                    o.faced += 1
                    if a == "fold":
                        o.folded_to += 1
                if a == "raise":
                    o.post_aggr += 1
                    bet_open = True
                elif a in ("check", "call"):
                    o.post_pass += 1
            shown = summary.get("shown") or {}
            board = summary.get("board") or []
            if shown and len(board) == 5:
                late = set(h["seat"] for h in hist if h["action"] == "raise" and h["street"] in ("turn", "river"))
                bc = [card_int(c) for c in board]
                bcat = evaluate(bc)[0]
                for k, cards in shown.items():
                    sk = int(k)
                    if sk == self.seat or sk not in late:
                        continue
                    o = self.opp(sk)
                    o.late_shown += 1
                    if evaluate([card_int(c) for c in cards] + bc)[0] <= bcat:
                        o.late_bluff += 1
            for s in range(self.n):
                if s == self.seat:
                    continue
                o = self.opp(s)
                o.hands += 1
                if s in vp:
                    o.vpip += 1
                if s in pr:
                    o.pfr += 1
        except Exception:
            pass
        try:
            self._learn_b(summary)
        except Exception:
            pass
        self.fired = set()

    def _learn_b(self, summary):
        """MASTER: per-seat tendencies for the new units, and the loss-budget accounting."""
        hist = summary.get("history", [])
        n = self.n
        me = self.seat
        button = None
        for h in hist:
            if h["action"] == "small_blind":
                button = (h["seat"] - 1) % n
                break
        if button is None and summary.get("hand_number", self.cur_hand) == self.cur_hand:
            button = self.btn
        bbseat = None if button is None else (button + 2) % n
        bets = [0] * n
        contrib = [0] * n
        pot = 0
        street = "preflop"
        raises = 0
        st_raises = 0
        opener = None
        first = set()
        f3b_done = False
        folded = set()
        for h in hist:
            s = h["seat"]
            a = h["action"]
            st = h["street"]
            amt = int(h.get("amount", 0) or 0)
            if st != street:
                street = st
                bets = [0] * n
                st_raises = 0
            if a in ("small_blind", "big_blind"):
                inc = max(0, amt - bets[s])
                bets[s] += inc
                contrib[s] += inc
                pot += inc
                continue
            if a == "all_in":
                a = "raise" if amt > max(bets) else "call"
                if a == "call":
                    amt = max(0, amt - bets[s])
            if st == "preflop":
                if s != me:
                    o = self.opp(s)
                    if s not in first:
                        if raises == 0 and bbseat is not None and s != bbseat and a in ("fold", "call", "raise"):
                            d = (s - button) % n
                            b = 2 if d == 1 else (1 if (d == 0 or n - d == 1) else 0)
                            o.rfi_d[b] += 1
                            if a == "raise":
                                o.rfi_n[b] += 1
                    elif raises >= 2 and s == opener and not f3b_done and max(bets) > bets[s]:
                        f3b_done = True
                        o.f3b_d += 1
                        if a == "fold":
                            o.f3b_n += 1
                first.add(s)
                if a == "raise":
                    raises += 1
                    if opener is None:
                        opener = s
            elif a == "raise":
                if st_raises == 0 and s != me:
                    o = self.opp(s)
                    o.nbets += 1
                    if (amt - bets[s]) < TINY_FRAC * max(1, pot):
                        o.ntiny += 1
                st_raises += 1
            if a == "raise":
                inc = max(0, amt - bets[s])
                bets[s] += inc
                contrib[s] += inc
                pot += inc
            elif a == "call":
                inc = max(0, amt)
                bets[s] += inc
                contrib[s] += inc
                pot += inc
            elif a == "fold":
                folded.add(s)
        if not self.fired:
            return
        # our net result this hand (side pots ignored: good enough for a budget)
        net = None
        if me in folded:
            net = -contrib[me]
        else:
            live = [s for s in range(n) if s != me and s not in folded and contrib[s] > 0]
            shown = summary.get("shown") or {}
            board = summary.get("board") or []
            if not live:
                net = pot - contrib[me]
            elif len(board) == 5 and self.my_hole:
                bc = [card_int(c) for c in board]
                mine = evaluate([card_int(c) for c in self.my_hole] + bc)
                best = None
                for s in live:
                    cards = shown.get(str(s)) or shown.get(s)
                    if cards:
                        sc = evaluate([card_int(c) for c in cards] + bc)
                        if best is None or sc > best:
                            best = sc
                if best is not None:
                    net = (pot - contrib[me]) if mine > best else (pot / 2.0 - contrib[me]) if mine == best else -contrib[me]
        if net is None:
            return
        for unit, s in self.fired:
            o = self.opp(s)
            o.spent[unit] = max(-B_BUDGET_BB, o.spent.get(unit, 0.0) - net / float(self.bbsize or 20))

    # -------------------------------------------------------------- helpers
    @staticmethod
    def raise_to(state, amount):
        lo, hi = state["min_raise_to"], state["max_raise_to"]
        amount = int(max(lo, min(hi, amount)))
        return {"action": "raise", "amount": amount}

    @staticmethod
    def passive(state):
        if "check" in state["legal_actions"]:
            return {"action": "check"}
        return {"action": "fold"}

    def act(self, state):
        t0 = time.perf_counter()
        try:
            out = self._act(state)
        except Exception:
            out = self.passive(state)
        dt = time.perf_counter() - t0
        self.used += dt
        if dt > 0.0065 and self.speed > 0.25:
            self.speed *= 0.5
        elif dt < 0.004 and self.speed < 1.0:
            self.speed = min(1.0, self.speed * 1.05)  # V5: recover after a one-off slow decision
        return out

    def _act(self, state):
        # deterministic per decision: same spot -> same randomness (noise-free A/B tests)
        self.rng.seed(zlib.crc32(("%s|%s|%s|%s|%s|%d|%d" % (
            state.get("hand_number"), state["street"], state["seat"], state["hole_cards"],
            state["board"], len(state["history"]), state["to_call"])).encode()))
        legal = state["legal_actions"]
        me = state["seat"]
        self.seat = me
        n = len(state["stacks"])
        self.n = n
        self.hand_no = state.get("hand_number", self.hand_no)
        if self.hand_no != self.cur_hand:
            self.cur_hand = self.hand_no
            self.fired = set()
        self.my_hole = state["hole_cards"]
        self.btn = state.get("button", self.btn)
        self.bbsize = state.get("big_blind", self.bbsize)
        folded = state["folded"]
        live_opps = [i for i in range(n) if i != me and not folded[i]]
        if not live_opps:
            return self.passive(state)
        if state["street"] == "preflop":
            return self.preflop(state, live_opps)
        return self.postflop(state, live_opps)

    # -------------------------------------------------------------- preflop
    def preflop(self, state, live_opps):
        legal = state["legal_actions"]
        me = state["seat"]
        n = len(state["stacks"])
        bb = state["big_blind"]
        hole = [card_int(c) for c in state["hole_cards"]]
        key = class_key(hole[0], hole[1])
        eq1 = PRE[key][0]
        to_call = state["to_call"]
        pot = state["pot"]
        bets = state["bets"]
        cur = max(bets)
        my_stack = state["stacks"][me] + bets[me]
        hist = state["history"]
        raisers = [h["seat"] for h in hist if h["street"] == "preflop" and h["action"] == "raise"]
        nraises = len(raisers)
        limpers = sum(1 for h in hist if h["street"] == "preflop" and h["action"] == "call")
        can_raise = "raise" in legal

        # players still to act after me (position)
        button = state["button"]
        sb = (button + 1) % n
        bbseat = (button + 2) % n
        behind = 0
        s = (me + 1) % n
        while s != (bbseat + 1) % n:
            if not state["folded"][s]:
                behind += 1
            s = (s + 1) % n
        if me == bbseat:
            behind = 0

        pair = (hole[0] >> 2) == (hole[1] >> 2)
        hi = max(hole[0] >> 2, hole[1] >> 2)
        lo = min(hole[0] >> 2, hole[1] >> 2)
        suited = (hole[0] & 3) == (hole[1] & 3)

        others = [i for i in range(n) if i != me]
        table_vpip = sum(self.opp(i).vpip_rate() for i in others) / len(others)
        loose_table = table_vpip > 0.45
        if nraises == 0:
            # unopened or limped pot
            if behind >= 5:
                th = 0.575
            elif behind >= 3:
                th = 0.55
            elif behind >= 1:
                th = 0.515
            else:
                th = 0.60  # BB option: raise only strong
            if me == sb % n and behind <= 1:
                th = 0.56
            if limpers >= 2:
                th += 0.01
            if loose_table:
                th -= 0.04 if table_vpip > 0.55 else 0.025
            # vs tables that call almost everything, raise any above-average hand
            behind_seats = [i for i in others if not state["folded"][i]]
            if behind_seats:
                bv = sum(self.opp(i).vpip_rate() for i in behind_seats) / len(behind_seats)
                bf = sum(self.opp(i).fold_rate() for i in behind_seats) / len(behind_seats)
                if bv > 0.6 and bf < 0.3:
                    th = min(th, 0.52)
            tight_table = table_vpip < 0.27 and limpers == 0
            if tight_table and behind <= 3:
                th = min(th, 0.47 if behind <= 2 else 0.52)
            if eq1 >= th and can_raise:
                size = (3 + limpers) * bb + (bb if behind == 0 else 0)
                if tight_table:
                    size = int(2.2 * bb)
                if loose_table:
                    size += bb + (bb if eq1 >= 0.62 else 0)
                return self.raise_to(state, size)
            if to_call == 0:
                return {"action": "check"}
            # cheap limp-behind / complete with speculative hands in position
            if PF_LIMP and to_call <= bb and limpers >= 1 and (pair or (suited and hi - lo <= 2 and lo >= 3) or eq1 >= 0.53):
                return {"action": "call"}
            if PF_LIMP and me == sb and to_call <= bb // 2 and eq1 >= 0.50:
                return {"action": "call"}
            return self.passive(state)

        # ---- facing a raise: equity vs the raiser's estimated range and pot odds
        last = raisers[-1]
        ro = self.opp(last)
        share = ro.pfr_rate() * 1.1
        if nraises >= 2:
            share = ro.reraise_rate() * 1.1
        share = max(0.05, min(1.0, share))
        eqR = range_eq(key, share)
        callers_in = sum(1 for h in hist if h["street"] == "preflop" and h["action"] == "call"
                         and h["seat"] != me and not state["folded"][h["seat"]])
        if U_PFLIVE:   # V9e: earlier raisers still in the hand count as opponents too (they were ignored)
            callers_in += sum(1 for r_ in set(raisers[:-1]) if r_ != me and r_ != last and not state["folded"][r_])
        eqM = eqR * (0.88 ** callers_in)
        po = to_call / (pot + to_call)
        stack_frac = to_call / max(1, my_stack)
        allin_call = stack_frac >= 0.8
        if (U_PFTIGHT and nraises >= 2 and key not in ("AA", "KK")
                and (state["stacks"][last] == 0 or to_call >= 0.5 * my_stack)
                and ro.reraise_rate() < PFTIGHT_RR):
            # V9d (Sun 09:58): vs an all-in re-raise from a seat that re-raises < 12% of the time, fold all but AA/KK.
            # Theory: such a range is ~QQ+/AK; QQ has ~39% and AK ~41% equity vs it, below the ~47% the price needs.
            return self.passive(state)
        if allin_call and U_ALLIN:

            if ro.vpip_rate() > 0.50 or ro.pfr_rate() > 0.30:
                margin = A_LOOSE + 0.02 * callers_in
            elif ro.vpip_rate() < 0.34 and ro.pfr_rate() < 0.24:
                margin = A_TIGHT + 0.03 * callers_in
            else:
                margin = A_MID + 0.03 * callers_in
        else:
            margin = 0.01 if allin_call else 0.05 + (0.03 if behind >= 2 else 0.0) + PF_CALL_ADD
        if pair and stack_frac <= 0.1:
            margin -= 0.04  # set value
        if can_raise and eqR >= (0.60 if nraises == 1 else 0.58) and eqM >= po:
            target = cur * 3 + callers_in * cur
            if target >= 0.35 * my_stack or nraises >= 2:
                return {"action": "all_in"}
            return self.raise_to(state, target)
        if (U_3BET and nraises == 1 and can_raise and last != me
                and not (ro.hands >= B_MIN_HANDS and ro.vpip_rate() > S3_MAXVPIP)):   # 08:57 fix: not vs maniac openers (maniacs table -57)
            # (S3) scratch bot's rule. Sim: bot(7) + these raises scores at par (+0.2 +- 3.6) while 3-betting 3x as often;
            # real hands: our existing 3-bets earn +8.5 bb each and the Table D leaders 3-bet 10-12% (we 3-bet 3%).
            d = (last - button) % n
            width = ro.rfi_rate(2 if d == 1 else (1 if (d == 0 or n - d == 1) else 0))
            pct = PCT.get(key, 0.5)
            value = pct <= max(0.035, 0.30 * width)
            bluff_ = False
            if U_3BET_BLUFF and not value and key in S3_BLOCKERS and callers_in == 0 and not (ro.hands >= B_MIN_HANDS and ro.vpip_rate() > 0.48):
                q = max(0.0, min(0.9, (ro.f3b_rate() - 0.50) * 2.5))
                bluff_ = self.rng.random() < q
            if value or bluff_:
                FIRES["3bet_value" if value else "3bet_bluff"] += 1
                ip = (me - button - 1) % n > (last - button - 1) % n
                target = (3.0 if ip else 3.8) * cur + callers_in * cur
                if target - bets[me] > 0.30 * state["stacks"][me]:
                    return {"action": "all_in"}
                return self.raise_to(state, target)
        if eqM >= po + margin:
            return {"action": "call"}
        return self.passive(state)

    # ------------------------------------------------------------- postflop
    def equity(self, hole, board, live_opps, budget, aggressor=None, need_cat=0, bluff=1.0):
        """Monte Carlo equity vs live opponents, each drawn from a range narrowed by VPIP.
        v2: the player betting at us is also conditioned on his action: his sampled hand must
        make at least `need_cat` using a hole card, except a `bluff` share of the time."""
        if aggressor is not None and aggressor in live_opps:
            live_opps = [aggressor] + [s for s in live_opps if s != aggressor]
        bcat = board_cat(board) if board else 0
        dead = set(hole) | set(board)
        deck = [c for c in range(52) if c not in dead]
        need = 5 - len(board)
        k = min(len(live_opps), 4)
        ths = []
        for s in live_opps[:k]:
            v = self.opp(s).vpip_rate()
            ths.append(eq_threshold(min(1.0, v * 1.15)) if v < 0.9 else 0.0)
        rng = self.rng
        sample = rng.sample
        deadline = time.perf_counter() + budget
        wins = 0.0
        n = 0
        ce = COMBO_EQ
        while True:
            d = sample(deck, need + 2 * k + 24)
            used = d[:need]
            pool = d[need:]
            full_board = board + used
            opp_hands = []
            p = 0
            ok = True
            for oi, th in enumerate(ths):
                got = False
                cond = oi == 0 and aggressor is not None and need_cat > 0
                while p + 1 < len(pool):
                    a, b = pool[p], pool[p + 1]
                    p += 2
                    key = (a, b) if a < b else (b, a)
                    if ce[key] >= th or rng.random() < 0.15:
                        if cond and rng.random() >= bluff:
                            cat = evaluate([a, b] + board)[0]
                            if cat < need_cat or cat <= bcat:
                                continue
                        opp_hands.append((a, b))
                        got = True
                        break
                if not got:
                    # Range exhaustion must not reuse cards already dealt to another seat.
                    # Fall back to an unconditioned legal hand from the remaining deck.
                    blocked = dead | set(used)
                    for previous in opp_hands:
                        blocked.update(previous)
                    remaining = [card for card in deck if card not in blocked]
                    a, b = sample(remaining, 2)
                    opp_hands.append((a, b))
            mine = evaluate(hole + full_board)
            best = None
            tie = 0
            beat = False
            for a, b in opp_hands:
                sc = evaluate([a, b] + full_board)
                if sc > mine:
                    beat = True
                    break
                if sc == mine:
                    tie += 1
            if not beat:
                wins += 1.0 / (1 + tie) if tie else 1.0
            n += 1
            if FIXED_ITERS:
                if n >= FIXED_ITERS:
                    break
                continue
            if n >= 16 and time.perf_counter() > deadline:  # v4a1: never fewer than 16 sims
                break
            if n >= 250:
                break
        eq = wins / n
        # opponents beyond the 4 sampled
        extra = len(live_opps) - k
        if extra > 0:
            eq *= 0.85 ** extra
        return eq

    def postflop(self, state, live_opps):
        legal = state["legal_actions"]
        me = state["seat"]
        bb = state["big_blind"]
        pot = state["pot"]
        to_call = state["to_call"]
        bets = state["bets"]
        cur = max(bets)
        street = state["street"]
        hole = [card_int(c) for c in state["hole_cards"]]
        board = [card_int(c) for c in state["board"]]
        can_raise = "raise" in legal
        hist = state["history"]
        # A1: as the preflop CALLER, heads-up on the flop with nothing to call: check air (no pair, no strong draw).
        # 54 rounds, our seat: air bets here -0.67 / -0.17 pot (odd/even rounds), checks +0.32 / +0.19; leaders bet this spot 3x less.
        if U_CALLERCHK and to_call == 0 and street == "flop" and len(live_opps) == 1:
            pf_r = [h["seat"] for h in hist if h["street"] == "preflop" and h["action"] == "raise"]
            if (pf_r and pf_r[-1] != me and self.opp(live_opps[0]).vpip_rate() <= CALLERCHK_MAXVPIP
                    and made_label(hole, board) == "air" and not strong_draw(hole, board)):
                return {"action": "check"}

        # time budget
        left = self.bank - self.used
        hands_left = max(1, getattr(self, "total_hands", 1000) - self.hand_no + 1)
        budget = min(0.003, max(0.0003, left / (hands_left * 1.6))) * self.speed  # V5: was capped at 0.8 ms (~16 sims)

        # who is betting at me?
        aggressor = None
        for h in reversed(hist):
            if h["street"] == street and h["action"] == "raise":
                aggressor = h["seat"]
                break
        need_cat, bluff = 0, 1.0
        man_on = False
        if to_call > 0 and aggressor is not None:
            ao_ = self.opp(aggressor)
            ag_ = ao_.aggr_rate()
            maniac = ao_.vpip_rate() > 0.55
            bluff = max(0.05, min(0.6, ag_ * 0.8 - 0.1))
            if street != "flop" and ao_.late_shown:
                w = ao_.late_shown / (ao_.late_shown + 5.0)
                bluff = w * ao_.sd_bluff() + (1 - w) * bluff
            if U_MANIAC and maniac and ao_.hands >= B_MIN_HANDS and ao_.ok("maniac"):
                # (B2) real hands: vs a 75%-VPIP, 100%-c-bet seat we gave back 172 bb/100 by folding. His bets say
                # little about his hand, so model most of them as unconditioned.
                man_on = True
                bluff = max(bluff, min(0.85, ag_ * 1.3))
            nr = sum(1 for h in hist if h["street"] == street and h["action"] == "raise")
            big = to_call >= BIG_FRAC * (pot - to_call) or state["stacks"][aggressor] == 0
            need_cat = 1
            if not maniac and street != "flop" and (big or nr >= 2):
                need_cat = 2
                bluff *= 0.5
        eq = self.equity(hole, board, live_opps, budget, aggressor if to_call > 0 else None, need_cat, bluff)
        pf_raisers = [h["seat"] for h in hist if h["street"] == "preflop" and h["action"] == "raise"]
        i_was_pf_aggr = bool(pf_raisers) and pf_raisers[-1] == me
        nopp = len(live_opps)
        fold_rate = sum(self.opp(s).fold_rate() for s in live_opps) / nopp
        station = fold_rate < 0.25

        if to_call == 0 and U_NOLEAD and street in ("turn", "river") and can_raise:
            # V5.2 (K): someone still in the hand raised our bet on an earlier postflop street.
            # Leading into him with one pair (or two pair on a paired board) is the main
            # stack-off leak: he re-raises all-in and we are committed. Check instead.
            raised_us = False
            for st_ in ("flop", "turn"):
                if st_ == street:
                    break
                we_bet = False
                for h in hist:
                    if h["street"] != st_ or h["action"] != "raise":
                        continue
                    if h["seat"] == me:
                        we_bet = True
                    elif we_bet and h["seat"] in live_opps:
                        raised_us = True
            if raised_us:
                my_cat = evaluate(hole + board)[0]
                if my_cat <= 1 or (my_cat == 2 and board_cat(board) >= 1):
                    return {"action": "check"}

        riv_thr = RIV_EQ
        if to_call == 0 and street == "river" and all(
                self.opp(s).fold_rate() < R_LOOSE_FOLD or self.opp(s).vpip_rate() > R_LOOSE_VPIP for s in live_opps):
            riv_thr = min(RIV_EQ, R_LOOSE_EQ)
        if to_call == 0 and U_RIVCHK and street == "river" and eq < riv_thr:
            # V5.5 (R): on the river a bet only gets called by better hands unless we are strong.
            # Out of position: check everything below RIV_EQ. In position (everyone checked to us):
            # check made hands (showdown value), keep the bluffs with nothing.
            acted_ = set(h["seat"] for h in hist if h["street"] == street)
            in_pos = all(s in acted_ for s in live_opps)
            if not in_pos:
                return {"action": "check"}
            if evaluate(hole + board)[0] > board_cat(board):
                return {"action": "check"}

        if to_call == 0 and U_OOPCHK and street in ("flop", "turn") and eq < (OOP_FLOP_EQ if street == "flop" else OOP_TURN_EQ):
            # V5.5 (O): first to act with nothing: real hands show these bets get raised ~30% and
            # fold out only ~25%. Check; keep in-position bets and strong draws.
            acted_ = set(h["seat"] for h in hist if h["street"] == street)
            if not all(s in acted_ for s in live_opps) and evaluate(hole + board)[0] <= board_cat(board):
                return {"action": "check"}

        if to_call == 0:
            # choose between check and bets of 50/75/100% pot by a simple EV model:
            # everyone folds with prob F (from observed fold rates); if called we
            # face a stronger calling range (equity shaded by how often they fold).
            if not can_raise:
                return {"action": "check"}
            fr = [self.opp(s).fold_rate() for s in live_opps]
            F = 1.0
            for x in fr:
                F *= x
            avg_f = sum(fr) / len(fr)
            eq_called = eq * (1.0 - 0.55 * avg_f)
            if street == "river":
                eq_called = eq * (1.0 - 0.7 * avg_f)
            ev_check = eq * pot * (0.85 if street != "river" else 1.0)
            best = ("check", ev_check)
            fracs = (0.5, 0.75, 1.0)
            if (U_STATION and street == "river" and eq >= 0.85
                    and all(self.opp(s).hands >= B_MIN_HANDS and self.opp(s).faced >= 10
                            and self.opp(s).fold_rate() < 0.30 and self.opp(s).ok("station") for s in live_opps)):
                ev_s = evaluate(hole + board)[0]
                if ev_s >= 2 and ev_s > board_cat(board):
                    fracs = (0.5, 0.75, 1.0, 1.5)   # (B3) scratch's river overbet, only into seats that pay off
            for frac in fracs:
                B = max(bb, int(pot * frac))
                # bigger bets fold out a bit more
                Fb = min(0.95, F * (0.9 + 0.2 * frac))
                callers = max(1.0, (1 - avg_f) * nopp)
                ev = Fb * pot + (1 - Fb) * (eq_called * (pot + B * (1 + callers)) - B)
                if ev > best[1]:
                    best = (frac, ev)
            if best[0] == "check":
                return {"action": "check"}
            if best[0] == 1.5:
                FIRES["station"] += 1
                for s in live_opps:
                    self.fired.add(("station", s))
            return self.raise_to(state, bets[me] + max(bb, int(pot * best[0])))

        # facing a bet
        pot_after = pot + to_call
        po = to_call / pot_after
        # v2: the aggressor's range is already conditioned on his bet inside equity()
        f = 0.97 if aggressor is not None else 0.9
        eff = eq * f
        if (U_TINY and aggressor is not None and can_raise and nr == 1 and to_call < TINY_FRAC * (pot - to_call)
                and self.opp(aggressor).tiny_bettor() and self.opp(aggressor).ok("tiny")):
            # (B1) WBot-like seats bet tiny with everything; calling lets them realise equity for free (we lost
            # 16 bb/100 to WBot). Raise for value only (scratch's rule minus its draw raises: WBot-like seats re-raise a lot).
            lab_ = made_label(hole, board)
            good_ = lab_ in ("top-pair", "overpair", "two-pair(both hole)", "two-pair(one hole)", "strong")
            if street == "river":
                good_ = good_ and eq >= 0.60
            if good_:
                FIRES["tiny"] += 1
                self.fired.add(("tiny", aggressor))
                return self.raise_to(state, max(cur * 3.5, cur + 0.5 * pot))
        if (U_WEAKPAIR and aggressor is not None and to_call >= WP_SIZE * (pot - to_call)
                and (WP_FLOP if street == "flop" else WP_TURN if street == "turn" else WP_RIVER)
                and (WP_MULTI or nopp == 1) and self.opp(aggressor).vpip_rate() <= WP_MAXVPIP):
            # (W) real hands: second pair / low pair / underpair calling a bet of two-thirds pot or more
            # wins 31% (flop), 20% (turn), 6% (river) and loses 400-550 chips per call. Top pair and overpairs are fine.
            ev_ = evaluate(hole + board)
            bc_w = board_cat(board)
            if (ev_[0] == 1 and bc_w == 0) or (ev_[0] == 2 and bc_w == 1):
                br_ = [c >> 2 for c in board]
                pr_ = ev_[1]
                if ev_[0] == 2 and br_.count(ev_[1]) == 2:
                    pr_ = ev_[2]
                if pr_ < max(br_):
                    return {"action": "fold"}
        if U_NOSTACKOFF:

            my_r = sum(1 for h in hist if h["street"] == street and h["seat"] == me
                       and h["action"] in ("raise", "all_in"))
            loose = aggressor is not None and self.opp(aggressor).vpip_rate() > 0.50
            if (my_r >= 1 and eq < 0.85) or (loose and eff >= 0.78 and eq < 0.90):
                return {"action": "call"} if eff >= po + 0.03 else {"action": "fold"}
        if U_PAIRCAP and aggressor is not None and self.opp(aggressor).vpip_rate() <= 0.55:
            my_cat = evaluate(hole + board)[0]
            bc_ = board_cat(board)
            one_pair = my_cat == 1 or (my_cat == 2 and bc_ >= 1)
            if one_pair and U_RAISEDPAIR:
                i_bet = any(h["street"] == street and h["seat"] == me and h["action"] == "raise" for h in hist)
                if i_bet and po > 0.2 and street == "flop":  # replay: helps on flop, hurts on turn
                    return {"action": "fold"}
            if one_pair:
                commit = to_call >= 0.5 * (state["stacks"][me] + bets[me])
                m_ = PAIRCAP_MARGIN if commit else PAIR_M
                if (U_TIGHTCALL and street in ("turn", "river") and to_call >= TIGHT_SIZE * (pot - to_call)
                        and self.opp(aggressor).vpip_rate() <= TIGHT_VPIP):
                    m_ = max(m_, TIGHT_MARGIN)  # keep V5.1's stricter rule where it applies
                if street == "flop" and to_call >= FLOP_OB_SIZE * (pot - to_call):
                    m_ = max(m_, FLOP_OB_M)
                need = po + m_
                return {"action": "call"} if eff >= need else {"action": "fold"}
        if eff >= 0.78 and can_raise:
            if eq >= 0.9 or state["stacks"][me] <= pot:
                return {"action": "all_in"}
            return self.raise_to(state, cur * 2 + pot)
        if (BLUFF_RAISE and can_raise and nopp == 1 and street != "river" and aggressor is not None
                and self.opp(aggressor).fold_rate() > (0.50 if U_BLUFF50 else 0.55) and eq > 0.3 and to_call <= pot * 0.6):
            return self.raise_to(state, cur * 3)
        if (U_TIGHTCALL and street in ("turn", "river") and aggressor is not None
                and to_call >= TIGHT_SIZE * (pot - to_call) and self.opp(aggressor).vpip_rate() <= TIGHT_VPIP):

            my_cat = evaluate(hole + board)[0]
            bcat_ = board_cat(board)
            if my_cat <= 1 or (my_cat == 2 and bcat_ >= 1):
                return {"action": "call"} if eff >= po + TIGHT_MARGIN else {"action": "fold"}
        m_call = CALL_M
        if man_on and evaluate(hole + board)[0] > board_cat(board):
            m_call -= 0.05   # (B2) scratch's maniac margin, made hands only
        if U_MWTIGHT and nopp >= 2 and street != "river" and not strong_draw(hole, board) and made_label(hole, board) in (
                "air", "board-pair-only", "weak-pair", "second-pair", "underpair"):
            m_call += MW_MARGIN
            FIRES["mw"] += 1
        if AIR_CALL_ADD and street != "river" and evaluate(hole + board)[0] <= board_cat(board):
            m_call += AIR_CALL_ADD
        if eff >= po + m_call:
            if man_on:
                FIRES["maniac"] += 1
                self.fired.add(("maniac", aggressor))
            return {"action": "call"}
        return {"action": "fold"}


__all__ = ["Agent"]
