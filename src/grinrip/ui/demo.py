"""Commande cachée demo-ui : affiche chaque boîte de dialogue pour les tester à la main."""

import time

from grinrip.ui import interaction


def run_demo(timeout: int = 30) -> int:
    print(f"1/3 Question (répondre Oui, Non, ou attendre {timeout} s)…")
    accepted = interaction.ask_rip("DVD_DE_DEMONSTRATION", timeout, episodes=2)
    print("    → rip accepté" if accepted else "    → rip refusé")

    print("2/3 Progression sur 10 s (le bouton Annuler doit l'interrompre)…")
    with interaction.ProgressWindow("Encodage de <DVD & DEMO>") as window:
        for percent in range(0, 101, 2):
            if window.cancelled:
                print("    → annulé par l'utilisateur")
                break
            window.update(percent, f"Encodage : {percent} % <test & échappement>")
            time.sleep(0.2)
        else:
            print("    → terminée")

    print("3/3 Message d'erreur…")
    interaction.show_error("Ceci est une erreur de démonstration.\nLe DVD aurait été éjecté.")
    print("    → fermé")
    return 0
