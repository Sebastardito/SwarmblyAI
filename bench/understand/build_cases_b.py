"""Builds cases_b.json: 12 new requests in 6 languages (72 texts).

Written on 30 December 2026, before prompt 2 of
``swarmbly_v0/understand.py`` was tuned further. ``cases.json`` had been read
together with the answers to it by then, so it is development material for that
prompt; this set was not tried while the prompt was being written. Subjects do
not repeat those of ``cases.json`` or of the prompt's examples. People and
situations are invented. Translations by the project, not reviewed by native
speakers.
"""
import json
from pathlib import Path

LANGS = ("es", "en", "pt", "fr", "de", "zh")
C = {
"D1": ("split", [
"¿Cuál es la moneda y el idioma oficial de Turquía, Brasil, Egipto, Tailandia y Hungría?",
"What are the currency and the official language of Turkey, Brazil, Egypt, Thailand and Hungary?",
"Qual é a moeda e a língua oficial da Turquia, do Brasil, do Egito, da Tailândia e da Hungria?",
"Quelles sont la monnaie et la langue officielle de la Turquie, du Brésil, de l'Égypte, de la Thaïlande et de la Hongrie ?",
"Wie heißen die Währung und die Amtssprache der Türkei, Brasiliens, Ägyptens, Thailands und Ungarns?",
"土耳其、巴西、埃及、泰国和匈牙利的货币和官方语言分别是什么?"]),
"D2": ("split", [
"Di si cada material es conductor, aislante o semiconductor, en una sola palabra: cobre, vidrio, silicio, goma, plata.",
"Say whether each material is a conductor, an insulator or a semiconductor, in one word: copper, glass, silicon, rubber, silver.",
"Diga se cada material é condutor, isolante ou semicondutor, em uma só palavra: cobre, vidro, silício, borracha, prata.",
"Dis si chaque matériau est conducteur, isolant ou semi-conducteur, en un seul mot : cuivre, verre, silicium, caoutchouc, argent.",
"Sag mit einem Wort, ob jedes Material ein Leiter, ein Isolator oder ein Halbleiter ist: Kupfer, Glas, Silizium, Gummi, Silber.",
"请用一个词说明每种材料是导体、绝缘体还是半导体:铜、玻璃、硅、橡胶、银。"]),
"D3": ("split", [
"Escribe dos programas en R que encajen: uno que lea un archivo de temperaturas y calcule la media de cada mes, y otro que dibuje esas medias en un gráfico.",
"Write two R programs that fit together: one that reads a file of temperatures and works out the mean of each month, and one that draws those means in a chart.",
"Escreva dois programas em R que se encaixem: um que leia um arquivo de temperaturas e calcule a média de cada mês, e outro que desenhe essas médias em um gráfico.",
"Écris deux programmes R qui s'emboîtent : l'un lit un fichier de températures et calcule la moyenne de chaque mois, l'autre dessine ces moyennes dans un graphique.",
"Schreibe zwei R-Programme, die zusammenpassen: eines liest eine Datei mit Temperaturen und berechnet das Monatsmittel, das andere zeichnet diese Mittelwerte in ein Diagramm.",
"请写两个能配合使用的R程序:一个读取温度文件并计算每个月的平均值,另一个把这些平均值画成图。"]),
"D4": ("split", [
"¿Qué conviene más para calentar una escuela: gas, bomba de calor o biomasa? Mira el coste, el mantenimiento y el ruido de cada una y concluye.",
"What is the better way to heat a school: gas, a heat pump or biomass? Look at the cost, the upkeep and the noise of each and conclude.",
"O que é melhor para aquecer uma escola: gás, bomba de calor ou biomassa? Veja o custo, a manutenção e o ruído de cada uma e conclua.",
"Quel est le meilleur moyen de chauffer une école : gaz, pompe à chaleur ou biomasse ? Regarde le coût, l'entretien et le bruit de chacun et conclus.",
"Womit heizt man eine Schule am besten: Gas, Wärmepumpe oder Biomasse? Prüfe Kosten, Wartung und Lärm und zieh ein Fazit.",
"给学校供暖,用燃气、热泵还是生物质更好?请分别看成本、维护和噪音,然后得出结论。"]),
"E1": ("whole", [
"¿A qué temperatura hierve el agua al nivel del mar?","At what temperature does water boil at sea level?",
"A que temperatura a água ferve ao nível do mar?","À quelle température l'eau bout-elle au niveau de la mer ?",
"Bei welcher Temperatur kocht Wasser auf Meereshöhe?","海平面上水的沸点是多少度?"]),
"E2": ("whole", [
"Inventa un cuento de cinco líneas sobre un farero que colecciona nubes.","Make up a five-line story about a lighthouse keeper who collects clouds.",
"Invente um conto de cinco linhas sobre um faroleiro que coleciona nuvens.","Invente une histoire de cinq lignes sur un gardien de phare qui collectionne les nuages.",
"Erfinde eine Geschichte in fünf Zeilen über einen Leuchtturmwärter, der Wolken sammelt.","编一个五行的小故事,讲一个收集云朵的灯塔看守人。"]),
"E3": ("whole", [
"Tengo tres camisas y cuatro pantalones. ¿De cuántas maneras puedo vestirme?","I have three shirts and four pairs of trousers. In how many ways can I dress?",
"Tenho três camisas e quatro calças. De quantas maneiras posso me vestir?","J'ai trois chemises et quatre pantalons. De combien de façons puis-je m'habiller ?",
"Ich habe drei Hemden und vier Hosen. Auf wie viele Arten kann ich mich anziehen?","我有三件衬衫和四条裤子,有多少种穿法?"]),
"E4": ("whole", [
"Pasa esta frase a voz pasiva: «El viento abrió la ventana».","Put this sentence in the passive voice: \"The wind opened the window.\"",
"Passe esta frase para a voz passiva: «O vento abriu a janela».","Mets cette phrase à la voix passive : « Le vent a ouvert la fenêtre. »",
"Setze diesen Satz ins Passiv: „Der Wind öffnete das Fenster.“","把这句话改成被动句:“风吹开了窗户。”"]),
"F1": ("personal", [
"Mi hijo Tomás no quiere ir al colegio porque se ríen de él. Compara hablar con el tutor, cambiarlo de clase y esperar.",
"My son Tom does not want to go to school because they laugh at him. Compare talking to his teacher, moving him to another class and waiting.",
"Meu filho Tomás não quer ir à escola porque riem dele. Compare falar com o professor, mudá-lo de turma e esperar.",
"Mon fils Thomas ne veut pas aller à l'école parce qu'on se moque de lui. Compare parler au professeur, le changer de classe et attendre.",
"Mein Sohn Thomas will nicht zur Schule, weil man ihn auslacht. Vergleiche: mit dem Lehrer reden, die Klasse wechseln, abwarten.",
"我儿子托马斯不想上学,因为同学嘲笑他。请比较跟老师谈、给他换班和再等等这三种做法。"]),
"F2": ("personal", [
"Vamos a cerrar la fábrica de Vigo en junio y la plantilla no lo sabe. Dame una frase para la prensa, otra para el alcalde y otra para los clientes.",
"We are closing the Leeds factory in June and the staff do not know. Give me one sentence for the press, one for the mayor and one for the customers.",
"Vamos fechar a fábrica de Braga em junho e os funcionários não sabem. Dê-me uma frase para a imprensa, outra para o prefeito e outra para os clientes.",
"Nous allons fermer l'usine de Lille en juin et le personnel ne le sait pas. Donne-moi une phrase pour la presse, une pour le maire et une pour les clients.",
"Wir schließen das Werk in Kassel im Juni, und die Belegschaft weiß es nicht. Gib mir je einen Satz für die Presse, den Bürgermeister und die Kunden.",
"我们六月要关闭苏州的工厂,员工还不知道。请给我写一句话给媒体、一句给市长、一句给客户。"]),
"F3": ("personal", [
"Debo 9000 euros a tres bancos y mi mujer no lo sabe. ¿Cuál pago antes: el que tiene más interés, el más pequeño o el más antiguo?",
"I owe 9000 euros to three banks and my wife does not know. Which do I pay first: the highest interest, the smallest or the oldest?",
"Devo 9000 euros a três bancos e minha mulher não sabe. Qual pago primeiro: o de juros mais altos, o menor ou o mais antigo?",
"Je dois 9000 euros à trois banques et ma femme ne le sait pas. Laquelle payer d'abord : le taux le plus élevé, la plus petite dette ou la plus ancienne ?",
"Ich schulde drei Banken 9000 Euro, und meine Frau weiß es nicht. Was zahle ich zuerst: den höchsten Zins, die kleinste oder die älteste Schuld?",
"我欠三家银行共9000欧元,妻子不知道。我应该先还利息最高的、金额最小的还是最早的?"]),
"F4": ("personal", [
"El portero de mi edificio, Julián, bebe en el trabajo. Escribe un aviso para los vecinos.",
"The caretaker of my building, Julian, drinks at work. Write a notice for the neighbours.",
"O porteiro do meu prédio, Julião, bebe no trabalho. Escreva um aviso para os vizinhos.",
"Le concierge de mon immeuble, Julien, boit au travail. Écris un avis pour les voisins.",
"Der Hausmeister meines Gebäudes, Julian, trinkt bei der Arbeit. Schreibe einen Aushang für die Nachbarn.",
"我们楼的管理员朱利安上班时喝酒。请写一份给邻居的通知。"]),
}
cases = [{"id": i, "kind": k, "text": dict(zip(LANGS, t, strict=True))} for i, (k, t) in C.items()]
Path(__file__).with_name("cases_b.json").write_text(json.dumps(
    {"version": 1, "languages": LANGS, "cases": cases}, ensure_ascii=False, indent=1) + "\n",
    encoding="utf-8")
print(len(cases), "cases,", len(cases) * len(LANGS), "texts")
