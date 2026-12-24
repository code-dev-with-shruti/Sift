# Compiler design

1. Lexical analysis turns characters into tokens, using finite automata.
2. Syntax analysis builds the parse tree. LL(1) is top down and needs left recursion removed. LR(1) is bottom up.
3. Semantic analysis checks types and scope with the symbol table.
4. Intermediate code: three address code, quadruples.
5. Optimisation: constant folding, dead code elimination, loop invariant motion.
6. Code generation and register allocation by graph colouring.

FIRST and FOLLOW sets come up in every paper. Practise two grammars.
