import sympy as sp
import numpy as np
import matplotlib.pyplot as plt

# Настройка красивого вывода формул в консоли
sp.init_printing(use_unicode=True)

# =====================================================================
# ЧАСТЬ 1: АНАЛИЗ И ВИЗУАЛИЗАЦИЯ ФУНКЦИИ (f(x) = x^2 * cos(x))
# =====================================================================
print("--- 1) Символьный анализ функции f(x) = x^2 * cos(x) ---")

x = sp.Symbol('x')
f = x**2 * sp.cos(x)

# 1. Вычисление производной и интеграла в аналитическом виде
derivative_f = sp.diff(f, x)
integral_f = sp.integrate(f, x) # Неопределенный интеграл (без константы C)

print(f"Исходная функция f(x) = {f}")
print(f"Её производная f'(x)  = {derivative_f}")
print(f"Её интеграл ∫f(x)dx   = {integral_f}\n")

# 2. Графическое отображение результатов
# Превращаем символьные выражения SymPy в быстрые функции NumPy для построения графика
f_num = sp.lambdify(x, f, 'numpy')
df_num = sp.lambdify(x, derivative_f, 'numpy')
inf_num = sp.lambdify(x, integral_f, 'numpy')

# Генерируем массив точек x для построения
x_vals = np.linspace(-5, 5, 400)

plt.figure(figsize=(10, 6))
plt.plot(x_vals, f_num(x_vals), label=f"$f(x) = {sp.latex(f)}$", color='blue', lw=2)
plt.plot(x_vals, df_num(x_vals), label=f"$f'(x) = {sp.latex(derivative_f)}$", color='red', linestyle='--')
plt.plot(x_vals, inf_num(x_vals), label=f"$\\int f(x)dx = {sp.latex(integral_f)}$", color='green', linestyle='-.')

plt.title("Анализ функции $f(x) = x^2 \\cos(x)$, её производной и интеграла", fontsize=12)
plt.xlabel("x")
plt.ylabel("y")
plt.axhline(0, color='black', linewidth=0.5, linestyle=':')
plt.axvline(0, color='black', linewidth=0.5, linestyle=':')
plt.grid(True, alpha=0.3)
plt.legend(loc='best', fontsize=10)
plt.tight_layout()


# =====================================================================
# ЧАСТЬ 2: РЕШЕНИЕ НЕЛИНЕЙНЫХ УРАВНЕНИЙ И СИСТЕМ
# =====================================================================
print("--- 2) Решение нелинейного уравнения ---")
# Возьмем уравнение: x^2 - exp(-x) = 0
eq1 = x**2 - sp.exp(-x)
print(f"Уравнение: {eq1} = 0")

# sp.solve пытается найти точные аналитические корни. 
# Если точного решения нет, используется nsolve для численного поиска возле начального приближения.
try:
    sol_exact = sp.solve(eq1, x)
    print(f"Точные корни: {sol_exact}")
except NotImplementedError:
    # Ищем численный корень рядом с x0 = 0.5
    sol_numeric = sp.nsolve(eq1, x, 0.5)
    print(f"Численный корень (в окрестности x0=0.5): x = {sol_numeric:.6f}")

print("\n--- 3) Решение системы нелинейных уравнений ---")
# Зададим систему из двух уравнений с переменными x и y:
# { x^2 + y^2 = 4  (Окружность)
# { y - exp(x) = 0 (Экспонента)
y = sp.Symbol('y')

eq_sys1 = x**2 + y**2 - 4
eq_sys2 = y - sp.exp(x)

print(f"Система уравнений:\n1) {eq_sys1} = 0\n2) {eq_sys2} = 0")

# Численное решение системы нелинейных уравнений с начальным приближением x0=0, y0=1
sol_sys = sp.nsolve((eq_sys1, eq_sys2), (x, y), (0, 1))
print(f"Численное решение системы: x = {sol_sys[0]:.6f}, y = {sol_sys[1]:.6f}")

# Отобразим построенный ранее график
plt.show()
