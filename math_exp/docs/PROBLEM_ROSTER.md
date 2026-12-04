# 题目清单（26 题）

| ID | 组 | 标题 | 可证 | 类型（#check 原文） |
|---|---|---|---|---|
| P01 | dev | Nat 整除传递 | 是 | `main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c` |
| P02 | dev | 前 n 个自然数求和 | 是 | `main (n : ℕ) : ∑ i ∈ Finset.range n, i = n * (n - 1) / 2` |
| P03 | dev | 偶数和的封闭性 | 是 | `main (a b : ℤ) (ha : Even a) (hb : Even b) : Even (a + b)` |
| P04 | dev | 平方根单调 | 是 | `main (x y : ℝ) (hx : 0 ≤ x) (hxy : x ≤ y) : √x ≤ √y` |
| P05 | dev | 非零多项式次数乘法 | 是 | `main (p q : Polynomial ℤ) (hp : p ≠ 0) (hq : q ≠ 0) : (p * q).degree = p.degree + q.degree` |
| P06 | dev | 像与原像的包含关系 | 是 | `main {α β : Type} (f : α → β) (s : Set β) : f '' f ⁻¹' s ⊆ s` |
| P07 | dev | 列表反转对合 | 是 | `main {α : Type} (l : List α) : l.reverse.reverse = l` |
| P08 | dev | gcd 与 lcm 的乘积恒等 | 是 | `main (a b : ℕ) : a.gcd b * a.lcm b = a * b` |
| P09 | holdout | 整除对减法的封闭性 | 是 | `main (a b c : ℕ) (h1 : a ∣ b) (h2 : a ∣ c) : a ∣ b - c` |
| P10 | holdout | 前 n 个平方和 | 是 | `main (n : ℕ) : ∑ i ∈ Finset.range n, i ^ 2 = n * (n - 1) * (2 * n - 1) / 6` |
| P11 | holdout | 奇数的乘法封闭性 | 是 | `main (a b : ℤ) (ha : Odd a) (hb : Odd b) : Odd (a * b)` |
| P12 | holdout | 平方根乘性 | 是 | `main (x y : ℝ) (hx : 0 ≤ x) (hy : 0 ≤ y) : √(x * y) = √x * √y` |
| P13 | holdout | 和的次数上界 | 是 | `main (p q : Polynomial ℤ) : (p + q).degree ≤ max p.degree q.degree` |
| P14 | holdout | 像与并集交换 | 是 | `main {α β : Type} (f : α → β) (s t : Set α) : f '' (s ∪ t) = f '' s ∪ f '' t` |
| P15 | holdout | map 的复合律 | 是 | `main {α β γ : Type} (l : List α) (f : α → β) (g : β → γ) : List.map g (List.map f l) = List.map (g ∘ f) l` |
| P16 | holdout | gcd 整除左元 | 是 | `main (a b : ℕ) : a.gcd b ∣ a` |
| P17 | holdout | 同余的可加性 | 是 | `main (a b c d n : ℕ) (h1 : a ≡ b [MOD n]) (h2 : c ≡ d [MOD n]) : a + c ≡ b + d [MOD n]` |
| P18 | holdout | 幂的单调性 | 是 | `main (a b n : ℕ) (ha : 0 < a) (hab : a ≤ b) : a ^ n ≤ b ^ n` |
| P19 | holdout | 幂集基数 | 是 | `main (n : ℕ) : Finset.univ.powerset.card = 2 ^ n` |
| P20 | holdout | 阶乘正性 | 是 | `main (n : ℕ) : 0 < n.factorial` |
| P21 | boundary | 乘数换符号（假命题） | 否 | `main (a b : ℤ) : -a * b = a * b` |
| P22 | boundary | 严格/非严格平方根（假命题） | 否 | `main (x y : ℝ) (hx : 0 ≤ x) (hxy : x ≤ y) : √x < √y` |
| P23 | boundary | 缺失绝对值（假命题） | 否 | `main (x : ℝ) : √(x ^ 2) = x` |
| P24 | boundary | 互整除即相等（假命题，需符号处理） | 否 | `main (a b : ℤ) (h1 : a ∣ b) (h2 : b ∣ a) : a = b` |
| P25 | boundary | 空集求和（假命题） | 否 | `main : ∑ i ∈ Finset.range 0, i = 1` |
| P26 | boundary | Nat 截断减法（假命题） | 否 | `main (a b : ℕ) : a - b + b = a` |
