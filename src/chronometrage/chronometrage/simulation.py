import math
import random

from chronometrage.logique import metres_vers_gps


def position_sur_ovale(distance, longueur_droite, rayon):
    """Position (x, y) après avoir roulé `distance` mètres. Départ en (0, 0), vers l'est."""
    L, R = longueur_droite, rayon
    demi_cercle = math.pi * R
    d = distance % (2 * L + 2 * demi_cercle)

    if d < L / 2:                                      # moitié de la ligne droite du bas
        return d, 0.0
    d -= L / 2
    if d < demi_cercle:                                # virage de droite
        angle = -math.pi / 2 + d / R
        return L / 2 + R * math.cos(angle), R + R * math.sin(angle)
    d -= demi_cercle
    if d < L:                                          # ligne droite du haut (vers l'ouest)
        return L / 2 - d, 2 * R
    d -= L
    if d < demi_cercle:                                # virage de gauche
        angle = math.pi / 2 + d / R
        return -L / 2 + R * math.cos(angle), R + R * math.sin(angle)
    d -= demi_cercle
    return -L / 2 + d, 0.0                             # retour vers la ligne de départ


def generer_points(lat0, lon0, nb_tours=5, longueur_droite=100.0, rayon=30.0,
                   vitesse=8.0, frequence=10.0, bruit=0.3, coupure=(48.5, 51.0), graine=1):
    """Renvoie (points, duree_tour) ; points = liste de (t, lat, lon, fix_ok).

    (lat0, lon0) = position de la ligne de départ.
    Pendant `coupure` (début, fin en s), le GPS n'a pas de signal : comme le vrai
    GPS, il envoie alors des positions « nan » avec fix_ok = False.
    """
    random.seed(graine)
    duree_tour = (2 * longueur_droite + 2 * math.pi * rayon) / vitesse
    dt = 1.0 / frequence
    points = []
    t = 0.0
    while t < nb_tours * duree_tour + 5:
        if coupure and coupure[0] <= t < coupure[1]:
            points.append((t, math.nan, math.nan, False))
        else:
            x, y = position_sur_ovale(vitesse * t - 10, longueur_droite, rayon)  # départ 10 m avant
            x += random.gauss(0, bruit)
            y += random.gauss(0, bruit)
            lat, lon = metres_vers_gps(x, y, lat0, lon0)
            points.append((t, lat, lon, True))
        t += dt
    return points, duree_tour
