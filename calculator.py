#!/usr/bin/env python3
"""Простой консольный калькулятор на Python."""


def calculate(a: float, b: float, operator: str) -> float:
    """Выполняет арифметическую операцию над двумя числами."""
    if operator == "+":
        return a + b
    if operator == "-":
        return a - b
    if operator == "*":
        return a * b
    if operator == "/":
        if b == 0:
            raise ZeroDivisionError("Деление на ноль запрещено.")
        return a / b
    raise ValueError("Неизвестная операция. Используйте +, -, * или /.")


def main() -> None:
    print("Калькулятор")
    print("Доступные операции: +, -, *, /")

    try:
        first = float(input("Введите первое число: "))
        op = input("Введите операцию: ").strip()
        second = float(input("Введите второе число: "))

        result = calculate(first, second, op)
        print(f"Результат: {result}")
    except ValueError as exc:
        print(f"Ошибка ввода: {exc}")
    except ZeroDivisionError as exc:
        print(f"Ошибка вычисления: {exc}")


if __name__ == "__main__":
    main()
