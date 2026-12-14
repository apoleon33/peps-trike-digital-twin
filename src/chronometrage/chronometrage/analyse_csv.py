import argparse
import csv
import math

from chronometrage.logique import CompteurTours, gps_vers_metres
from chronometrage.simulation import generer_points

# Ligne de départ par défaut (PROVISOIRE, la même que dans config/chronometrage.yaml)
LIGNE_PAR_DEFAUT = (50.6327610, 3.0497774, 50.6328999, 3.0499576)


def lire_csv(fichier):
    """Renvoie une liste de (t, lat, lon, fix_ok), triée par heure."""
    points = []
    with open(fichier, newline="") as f:
        for ligne in csv.DictReader(f):
            fix_ok = ligne.get("status", "0") != "-1"
            points.append((float(ligne["temps"]), float(ligne["latitude"]),
                           float(ligne["longitude"]), fix_ok))
    return sorted(points)


def main():
    parser = argparse.ArgumentParser(description="Compte les tours dans un CSV de positions GPS")
    parser.add_argument("fichier", nargs="?", help="CSV à analyser (sinon : données simulées)")
    parser.add_argument("--ligne", nargs=4, type=float, metavar=("LAT_A", "LON_A", "LAT_B", "LON_B"),
                        default=LIGNE_PAR_DEFAUT, help="extrémités de la ligne de départ")
    parser.add_argument("--sans-graphique", action="store_true")
    args = parser.parse_args()

    a, b = (args.ligne[0], args.ligne[1]), (args.ligne[2], args.ligne[3])
    if args.fichier:
        points = lire_csv(args.fichier)
        duree_reelle = None
    else:
        milieu = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        points, duree_reelle = generer_points(*milieu)
        print("Données simulées (piste ovale, 5 tours, une coupure GPS au 1er passage)")

    compteur = CompteurTours(a, b)
    t0 = points[0][0]
    for t, lat, lon, fix_ok in points:
        ev = compteur.ajouter_point(t, lat, lon, fix_ok)
        if ev is None:
            continue
        alerte = "   <- pendant une coupure GPS, peu fiable" if ev["suspect"] else ""
        if ev["type"] == "depart":
            print(f"Départ à t = {ev['temps_passage'] - t0:.2f} s{alerte}")
        else:
            print(f"Tour {ev['numero']} : {ev['temps_tour']:.2f}  s : {ev['temps_total']:.2f} s{alerte}")

    r = compteur.resultat()
    print(f"\n{r['points_utilises']} positions utilisées, {r['points_sans_fix']} sans signal GPS, "
          f"{r['sauts_gps_ignores']} sauts GPS ignorés")
    if duree_reelle:
        print(f"Durée réelle d'un tour (simulation) : {duree_reelle:.2f} s")
    print(f"Nombre de tours : {r['tours']}")
    if r["tours"]:
        print(f"Meilleur tour   : {r['meilleur']:.2f} s")
        print(f"Temps total     : {r['temps_total']:.2f} s")
    if r["depart"] is None:
        print("Aucun passage de la ligne détecté : vérifier les coordonnées de la ligne.")

    if not args.sans_graphique:
        import matplotlib.pyplot as plt
        xy = [gps_vers_metres(lat, lon, compteur.lat0, compteur.lon0)
              for _, lat, lon, ok in points if ok and not math.isnan(lat)]
        plt.figure(figsize=(7, 6))
        plt.plot([p[0] for p in xy], [p[1] for p in xy], ".", markersize=2,
                 color="tab:blue", label="positions GPS")
        plt.plot([compteur.a[0], compteur.b[0]], [compteur.a[1], compteur.b[1]],
                 color="tab:red", linewidth=3, label="ligne de départ")
        plt.axis("equal")
        plt.xlabel("x (m, vers l'est)")
        plt.ylabel("y (m, vers le nord)")
        plt.title(f"{r['tours']} tours détectés")
        plt.legend(loc="best")
        plt.savefig("trajet.png", dpi=120, bbox_inches="tight")
        print("Graphique enregistré dans trajet.png")
        plt.show()


if __name__ == "__main__":
    main()
