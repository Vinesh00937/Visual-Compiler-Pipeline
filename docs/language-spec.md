# VisiLang — Language Specification (v1.0)

VisiLang is the small, statically typed language compiled by this
project. It is deliberately small enough to implement correctly in
every phase, and expressive enough to show declarations, expressions,
control flow, functions, and optimization.

## 1. Keywords

```
int float string bool void
if else while for func return print input true false
```

## 2. Types

| Type | Values | Notes |
|---|---|---|
| `int` | `0`, `-42`, `123` | 64-bit-style integer literals |
| `float` | `3.14`, `0.5` | decimal literals |
| `string` | `"hello"` | double-quoted, `\"` and `\\` escapes |
| `bool` | `true`, `false` | |

`int` widens to `float` in assignments and mixed arithmetic; every
other combination must match exactly.

## 3. Operators (precedence, high → low)

| Precedence | Operators |
|---|---|
| 1 (highest) | unary `-`, `!` |
| 2 | `*`, `/`, `%` |
| 3 | `+`, `-` |
| 4 | `<`, `<=`, `>`, `>=` |
| 5 | `==`, `!=` |
| 6 | `&&` |
| 7 (lowest) | `||` |

Assignment: `=`, `+=`, `-=`, `*=`, `/=`. Delimiters: `; , ( ) { }`.

## 4. Grammar (CFG)

```
Program  -> StmtList EOF
StmtList -> Stmt StmtList | epsilon
Stmt     -> Decl | Assign | If | While | For | Print | Block | FuncDecl | Return
Decl     -> Type ID ( = Expr )? ;
Assign   -> ID ( = | += | -= | *= | /= ) Expr ;
If       -> if ( Expr ) Block ( else Block )?
While    -> while ( Expr ) Block
For      -> for ( Decl | Assign | ;  Expr? ; Assign? ) Block
Print    -> print ( ExprList ) ;
Block    -> { StmtList }
FuncDecl -> func Type ID ( ParamList? ) Block
Param    -> Type ID
Return   -> return Expr? ;
Expr     -> OrExpr
E  -> T E'        E' -> + T E' | - T E' | epsilon
T  -> F T'        T' -> * F T' | / F T' | % F T' | epsilon
F  -> ( Expr ) | ID | INT | FLOAT | STRING | BOOL | ! F | - F
```

The expression sub-grammar is LL(1): FIRST/FOLLOW sets and the full
parsing table are available from `GET /api/grammar` and in the
Grammar tab. There are no LL(1) conflicts.

## 5. Type rules

- Arithmetic `+ - * / %` needs numeric operands; `+` also concatenates
  two strings. `%` needs integers.
- Relational `< <= > >=` needs numeric operands and yields `bool`.
- `==` / `!=` need operands of the same type (or both numeric).
- `&&` / `||` / `!` need `bool`.
- `if` / `while` / `for` conditions must be `bool`.
- Assignment target type must accept the value type.
- Function calls check argument count and argument types.

## 6. Scope rules

- A variable must be declared before use; use of an undeclared name
  is error SEM001.
- Redeclaring a name in the same scope is error SEM002.
- Blocks and function bodies open a new scope; an inner scope may
  shadow an outer name.
- Function parameters are scoped to the function body.

## 7. Intermediate representation

Three-Address Code, e.g.

```
Source:  a = b + c * d;
TAC:     t1 = c * d
         t2 = b + t1
         a = t2
```

Quadruples are `(op, arg1, arg2, result)`; triples drop the result
column and refer to temporaries by instruction index `(n)`; indirect
triples add a statement list of pointers into the triple table.

## 8. Target instruction set (educational assembly)

```
MOV Rd, #imm / MOV Rd, "str"     ADD/SUB/MUL/DIV/MOD Rd, Ra, Rb
LOAD Rd, var     STORE var, Rs   CMP Ra, Rb
JMP label  JE/JNE/JLT/JLE/JGT/JGE label
PRINT x   PUSH x   CALL f, n   RET x   HALT
```

Registers R0–R3, round-robin allocation; variables live in memory.
Boolean comparisons are emitted as `CMP` + conditional jump to a
`MOV #1 / MOV #0` pair.

## 9. Example programs

See `samples/`: arithmetic, if-else + while, for + function,
optimizer demo, and a program with deliberate errors.

## 10. Known limits

No arrays, no user input at runtime, no short-circuit `&&`/`||`
(code is emitted as a boolean TAC operation), no loop optimizations.
