# LaTeX profile of CO-META

The formulas of a problem are stored as LaTeX text (`hasLatexExpression`): objectives, constraints, heuristic information, values derived from the data (`ExpressionValue`) and the definitions of derived quantities (`DerivedQuantity`). Only the closed profile described here is allowed, so that any program can evaluate the expressions and give them the same meaning. The quantities they use are identified by their `hasLatexSymbol`.

## Formulas
- **Objectives, heuristic information and expression values** are expressions: `\sum_{i=1}^{N} v_i x_i`.
- **Constraints** are conditions, with their comparator and, if any, their universal quantifier, before or after the condition: `x_i \leq 1 \quad \forall i \in \{1, \ldots, N\}`.
- **Definitions of derived quantities** are written as an equality between the symbol with its indices and its value, with the quantifiers that give the ranges of the indices: `\eta_{i, d} = |\{p \in \{1, \ldots, P\} : x_p = i \land \pi_{p, d} = 1\}| \quad \forall i \in \{1, \ldots, R\}, d \in \{1, \ldots, D\}`.
- **Expression values** use the data of the problem, not its decision variables: `J \cdot D`.

## Syntax
| Element | Syntax |
|---|---|
| Comparators | `=`, `\neq`, `<`, `\leq`, `>`, `\geq`, and chains such as `0 \leq x_i \leq 1` |
| Connectives | `\land`, `\lor`, `\neg`, `\Rightarrow`; from the weakest: `\Rightarrow`, `\lor`, `\land`, `\neg` |
| Quantifier | `\forall i \in S`, before or after the condition |
| Sets | `\{a, \ldots, b\}`, `\{a, b, c\}`, `\{ i \in S : P(i) \}`, a set of an array of sets (`I_p`, see below), and `\|S\|` for their size |
| Membership | `e \in S` and `e \notin S`, for a range, a list or a set of an array of sets |
| Aggregates | `\sum`, `\prod`, `\min`, `\max`, over `_{i=a}^{b}`, `_{i \in S}` or `_{i \in S : P(i)}` |
| Indicator | `[P]` is 1 when the condition P holds and 0 otherwise (Iverson bracket); brackets around an expression only group it |
| Functions | `\sqrt`, `\frac`, `\|x\|`, `\lfloor x \rfloor`, `\lceil x \rceil`, `\exp`, `\ln`, `\log` (natural logarithm), `\min(a, b)`, `\max(a, b)`, `\bmod` |
| Absent value | `\top` (see below) |

## Indices
- Indices start at 1.
- A subscript is a list of indices (`x_i`, `d_{ij}`, `X_{x_i}`): juxtaposed terms in a subscript are separate indices, so a product in an index is written with `\cdot` (`x_{2 \cdot i}`, not `x_{2i}`).
- A column of a table is indexed by record (`v_i`), an array by one index per dimension, in order (`d_{ij}` for a matrix, `W_{n,d,j}` for three dimensions).
- Values of decision variables can be used as indices (`X_{x_i}`).

## Arrays of sets
A column whose value in each record is a set (`hasValueShape`) is an array of sets, like `array[P] of set of R` in MiniZinc (Nethercote et al., 2007): `I_p` is the set of the record p, whose members are values of the domain of the column, from 1 to its upper bound (e.g. the indices of the rooms incompatible with patient p). It is used as a set, never as a number: `x_p \in I_p`, `\sum_{r \in I_p} C_r`, `|I_p|`.

## Empty sets
Over an empty set, the sum is 0, the product 1, the minimum +∞ and the maximum −∞ (infimum and supremum of the empty set). For example, `\max(0, \max_{p \in S} E_p - \min_{p \in S} E_p)` is 0 when S is empty.

## Absent value
`\top` is the absent value of an optional value domain (`isOptional`): the value a decision variable takes when its decision is not made, such as a patient who is not admitted. Its semantics is that of the option types of MiniZinc 2.9 (Mears et al., 2014):
- `x = \top` holds when x is absent; `x = y` holds only when both are absent, or both are present and equal; `\neq` is its negation;
- `<`, `\leq`, `>` and `\geq` hold when either side is absent;
- in `+` and `-` an absent value counts as 0, and in `\cdot` and `/` as 1;
- aggregates drop absent values;
- an index that involves an absent value gives an absent value.

So `a_p \geq 1` holds and `a_p - Q_p` is `-Q_p` when `a_p` is absent: conditions on the values that are present are written with `a_p \neq \top`, e.g. `\sum_{p \in \{1, \ldots, P\} : a_p \neq \top} (a_p - Q_p)`.

## References
- Nethercote, N., Stuckey, P. J., Becket, R., Brand, S., Duck, G. J. and Tack, G. (2007). MiniZinc: Towards a standard CP modelling language. *Proc. CP 2007*, LNCS 4741, Springer.
- Mears, C., Schutt, A., Stuckey, P. J., Tack, G., Marriott, K. and Wallace, M. (2014). Modelling with option types in MiniZinc. *Proc. CPAIOR 2014*, LNCS 8451, Springer. doi:10.1007/978-3-319-07046-9_7
