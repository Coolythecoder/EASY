# Language Basics

This page teaches the core syntax of E@SY.

## Comments

Comments start with `//`.

```easy
// This line is ignored.
print("Hello")
```

## Values

E@SY supports:

```easy
123
3.14
"hello"
true
false
null
```

## Variables

Use `let` to create a variable.

```easy
let x = 10
let name = "Joe"
let alive = true
```

You can also write the type:

```easy
let health: int = 100
let speed: float = 300.0
let title: string = "Demo"
let active: bool = true
```

Reassign a variable with `=`.

```easy
let x = 10
x = x + 5
print(x)
```

Use `const` when a value should not change.

```easy
const TILE_SIZE: int = 32
const PLAYER_SPEED: float = 260
```

This is not allowed:

```easy
const lives: int = 3
lives = 2
```

## Common Types

Primitive types:

```text
int
float
bool
string
void
```

Game types:

```text
texture
spritesheet
font
sound
music
camera2d
tilemap
animation
```

## Math

```easy
print(1 + 2 * 3)
print(10 - 3)
print(4 * 5)
print(10 / 2)
print(10 % 3)
```

Math uses normal precedence, so `1 + 2 * 3` is `7`.

## Comparisons

```easy
print(10 > 5)
print(10 >= 10)
print(3 < 4)
print(3 <= 2)
print(1 == 1)
print(1 != 2)
```

## Booleans

```easy
let x = 10

if x > 5 and x < 20 {
    print("valid")
}

if not false {
    print("true")
}
```

## If And Else

```easy
let score = 75

if score >= 50 {
    print("pass")
} else {
    print("fail")
}
```

## While Loops

```easy
let i = 0

while i < 5 {
    print(i)
    i = i + 1
}
```

## For Loops

Use `range(start, end)` to count upward. The end value is not included.

```easy
for i in range(0, 5) {
    print(i)
}
```

This prints:

```text
0
1
2
3
4
```

You can also loop over arrays:

```easy
let numbers: array<int> = [1, 2, 3]

for value in numbers {
    print(value)
}
```

Use `continue` to skip to the next loop turn:

```easy
for i in range(0, 5) {
    if i == 2 {
        continue
    }

    print(i)
}
```

Use `break` to leave a loop early:

```easy
for i in range(0, 10) {
    if i == 4 {
        break
    }

    print(i)
}
```

## Functions

Functions use `fn`.

```easy
fn add(a: int, b: int) -> int {
    return a + b
}

print(add(5, 10))
```

Use `void` when a function does not return a value.

```easy
fn say_hello(name: string) -> void {
    print("Hello")
    print(name)
}
```

## Structs

Structs group values together.

```easy
struct Player {
    x: float
    y: float
    health: int
}

let player: Player = Player {
    x = 100
    y = 200
    health = 3
}

print(player.health)
```

Change a field with dot syntax:

```easy
player.x = player.x + 10
```

## Arrays

Arrays hold multiple values of the same type.

```easy
let scores: array<int> = [10, 20, 30]
print(scores[0])
print(len(scores))
```

Use `push` to add a value:

```easy
let scores: array<int> = []
scores.push(10)
scores.push(20)
```

For empty arrays, add a type annotation so E@SY knows what kind of values will
go inside.

Useful array helpers:

```easy
print(scores.count)
print(scores.is_empty())
scores.remove_at(0)
scores.clear()
```

`remove_at(index)` removes one item and shifts later items down.

## Imports

Use `import` to split code across files.

```easy
import "modules/player_tools.easy"
```

Import paths are relative to the file that contains the import. They must point
to `.easy` files.

## Blocks And Scope

Braces create blocks:

```easy
{
    let message = "inside"
    print(message)
}
```

Variables created inside a block only exist inside that block.

## Built-In Script Functions

```easy
print(value)
input(prompt)
len(value)
str(value)
num(value)
type(value)
range(start, end)
save_int(path, value)
load_int(path, default)
save_float(path, value)
load_float(path, default)
save_text(path, value)
load_text(path, default)
```

Save paths are relative to the executable working folder. They cannot be
absolute and cannot contain `../`.
