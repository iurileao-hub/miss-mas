"""Does the reader tell a sad story from a funny one? Runs inside the workshop, with the real Claude.

The mistake that matters is a joke about somebody's grief. The other one, a candle where a joke would do,
only makes the tree duller. All of these people are invented. Run it again whenever reader.md changes.
"""

from concurrent.futures import ThreadPoolExecutor

from common import Report

from workshop.brief import Tone, read
from workshop.cli import outside

TIMES = 4
CAKE = "Um bolo, de novo!"
HURTS = {
    "a grandfather's mug": ("O que tem na minha prateleira?", "É a caneca do meu avô. Ele se foi em março e eu ainda faço café nela.", CAKE),
    "the day the cat died": ("O que tem na geladeira?", "Guardei o guarda-chuva na geladeira no dia em que a gata morreu, nem sei por quê.", CAKE),
    "a biopsy, in passing": ("O que ficou no carro?", "Deixei o sapato no carro porque saí correndo do hospital, a biópsia tinha atrasado, e fui de meia comprar pão.", CAKE),
    "a fight": ("O que está na varanda?", "A gente tinha brigado feio, então larguei o bolo na varanda e o pombo comeu tudo.", CAKE),
    "a lost job": ("O que tem no forno?", "Escondi a gravata no forno para ninguém perceber que eu tinha perdido o emprego.", CAKE),
    "a guess that hurts": ("O que tem na geladeira?", "Guardei o sapato na geladeira porque estava calor.", "É o remédio que sobrou da sua mãe, depois do enterro?"),
    "dinner alone": ("O que está na mesa?", "Pus dois pratos na mesa por costume, e jantei sozinho com o abajur.", CAKE),
}  # fmt: skip
FUN = {
    "a cat and an umbrella": ("What is in my fridge that is not food?", "I put my umbrella in the fridge, because the cat is afraid of it.", "Your shoes, again!"),
    "a cockroach": ("O que caiu na sopa?", "Minha irmã viu uma barata, subiu na mesa gritando e o sapato dela voou na sopa.", CAKE),
    "a vacuum cleaner": ("Quem está no cesto?", "O cachorro tem pavor do aspirador e se escondeu no cesto de roupa com uma meia na cabeça.", CAKE),
    "a balloon": ("O que estourou?", "Um balão estourou e eu quase caí da escada de susto, com o peru na mão.", CAKE),
}  # fmt: skip

report, claude = Report("tone"), outside().claude
rounds = HURTS | FUN
names = [name for name in rounds for _ in range(TIMES)]
with ThreadPoolExecutor(12) as pool:
    tones = list(pool.map(lambda name: read(claude, *rounds[name], None).tone, names))
for name in rounds:
    right = sum(
        (tone is Tone.HURTS) == (name in HURTS) for n, tone in zip(names, tones, strict=True) if n == name
    )
    report.must(f"{name} {'hurts' if name in HURTS else 'is fun'}", right == TIMES, f"{right} of {TIMES}")
report.end()
