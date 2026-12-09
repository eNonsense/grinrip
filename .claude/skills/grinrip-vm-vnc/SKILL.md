---
name: grinrip-vm-vnc
description: Ouvre ou ferme les fenêtres VNC des VM de test grinrip (libvirt session de l'hôte de test, alias SSH grinrip-test), avec reconnexion automatique toutes les 10 s si une connexion est perdue. Déclencheurs : "open x-session vm test grinrip", "open x-session vm test vnc", "ouvre les VM de test", "VNC des VM grinrip", "Fermer les connexions vm test grinrip", "ferme les VNC des VM".
---

# VNC des VM de test grinrip

Le script `vnc.sh` (dans le dossier de cette skill) fait tout. Lance-le avec le chemin absolu de ce dossier.

## Ouvrir ("open-x-sessions")

```bash
<dossier de la skill>/vnc.sh start            # les VM allumées
<dossier de la skill>/vnc.sh start <VM>…      # celles-là, même éteintes
```

- Une fenêtre TigerVNC par VM allumée dans `qemu:///session` sur l'hôte de test (ou par VM nommée), chacune dans un tunnel SSH vers `127.0.0.1` de l'hôte, sur le premier port local libre à partir de `15900`.
- Un superviseur par VM, détaché de Claude Code (`setsid`) : quand le tunnel ou la fenêtre se ferme (connexion perdue, VM redémarrée, fenêtre fermée à la main), il relance l'ensemble 10 s plus tard, puis toutes les 10 s tant que la connexion échoue (VM éteinte, hôte injoignable). Pendant ce temps, une petite fenêtre « <VM> — VNC déconnecté » (`waiting.py`, GTK 3) reste à l'écran avec le résultat du dernier essai et le décompte du suivant ; elle disparaît dès que la fenêtre VNC est rouverte. La VM n'est jamais démarrée : ne jamais faire `virsh start` sans que l'utilisateur le demande (un test peut être en cours).
- Relancer `start` ne double pas une VM déjà supervisée.
- Rends compte avec la sortie du script, puis `vnc.sh status` quelques secondes plus tard pour dire quelles fenêtres sont ouvertes et quelles VM sont éteintes.

## Fermer ("close-x-sessions")

```bash
<dossier de la skill>/vnc.sh stop
```

Tue chaque superviseur avec son groupe de processus (tunnel et fenêtre compris). Les VM continuent de tourner.

## État et dépannage

- `vnc.sh status` : superviseurs actifs et dernière ligne de leur log.
- Logs : `$XDG_RUNTIME_DIR/grinrip-vm-vnc/<VM>.log`.
- Il faut une session graphique (`DISPLAY`) et `vncviewer` (TigerVNC). `GRINRIP_TEST_HOST` change l'alias SSH.
- Ne jamais écrire le nom, l'adresse ou le compte de l'hôte de test dans le dépôt : seulement l'alias `grinrip-test`.
