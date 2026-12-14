import math

RAYON_TERRE = 6_371_000  # mètres


# ---------------------------------------------------------------------------
# 1. Conversion GPS <-> mètres
# ---------------------------------------------------------------------------
def gps_vers_metres(lat, lon, lat0, lon0):
    """Convertit (lat, lon) en (x, y) en mètres autour de l'origine (lat0, lon0).

    x vers l'est, y vers le nord. Très précis sur quelques kilomètres.
    """
    x = math.radians(lon - lon0) * RAYON_TERRE * math.cos(math.radians(lat0))
    y = math.radians(lat - lat0) * RAYON_TERRE
    return x, y


def metres_vers_gps(x, y, lat0, lon0):
    """L'inverse : (x, y) en mètres -> (lat, lon)."""
    lat = lat0 + math.degrees(y / RAYON_TERRE)
    lon = lon0 + math.degrees(x / (RAYON_TERRE * math.cos(math.radians(lat0))))
    return lat, lon


# ---------------------------------------------------------------------------
# 2. Est-ce que le trajet P1 -> P2 coupe la ligne A -> B ?
# ---------------------------------------------------------------------------
def produit_vectoriel(ux, uy, vx, vy):
    """Son signe dit si v est à gauche (+) ou à droite (-) de u."""
    return ux * vy - uy * vx


def croise_la_ligne(p1, p2, a, b):
    """Si le trajet p1->p2 coupe [a, b], renvoie (f, sens), sinon None.

    f    : où a lieu le croisement sur le trajet (0.5 = au milieu)
    sens : +1 ou -1 selon le côté d'où vient le trike
    """
    rx, ry = p2[0] - p1[0], p2[1] - p1[1]      # déplacement du trike
    sx, sy = b[0] - a[0], b[1] - a[1]          # direction de la ligne
    denominateur = produit_vectoriel(rx, ry, sx, sy)
    if denominateur == 0:                      # parallèles : jamais de croisement
        return None
    qx, qy = a[0] - p1[0], a[1] - p1[1]
    f = produit_vectoriel(qx, qy, sx, sy) / denominateur   # où sur le trajet du trike
    u = produit_vectoriel(qx, qy, rx, ry) / denominateur   # où sur la ligne A-B
    if 0 < f <= 1 and 0 <= u <= 1:
        sens = 1 if produit_vectoriel(sx, sy, rx, ry) > 0 else -1
        return f, sens
    return None


# ---------------------------------------------------------------------------
# 3. Le compteur de tours
# ---------------------------------------------------------------------------
class CompteurTours:
    """Compte les tours d'UN trike, en recevant les positions une par une.

    C'est exactement ce dont a besoin un nœud ROS 2 : à chaque message GPS,
    on appelle ajouter_point(...), qui répond « rien », « départ » ou « tour ».
    """

    def __init__(self, ligne_a, ligne_b, temps_min_tour=10.0, sens_voulu=0,
                 trou_max=2.0, vitesse_max=15.0, marge_bruit=3.0):
        """
        ligne_a, ligne_b : extrémités de la ligne de départ, en GPS (lat, lon).
        temps_min_tour   : un tour plus court est impossible -> ignoré (anti-rebond).
        sens_voulu       : 0 = les deux sens comptent ; +1 ou -1 = un seul sens.
        trou_max         : écart (s) entre deux points au-delà duquel un passage est « suspect ».
        vitesse_max      : vitesse impossible pour le trike (m/s) -> saut GPS.
        marge_bruit      : tolérance (m) pour le tremblement normal du GPS.
        """
        # Origine du repère en mètres = milieu de la ligne de départ
        self.lat0 = (ligne_a[0] + ligne_b[0]) / 2
        self.lon0 = (ligne_a[1] + ligne_b[1]) / 2
        self.a = gps_vers_metres(ligne_a[0], ligne_a[1], self.lat0, self.lon0)
        self.b = gps_vers_metres(ligne_b[0], ligne_b[1], self.lat0, self.lon0)

        self.temps_min_tour = temps_min_tour
        self.sens_voulu = sens_voulu
        self.trou_max = trou_max
        self.vitesse_max = vitesse_max
        self.marge_bruit = marge_bruit
        self.remettre_a_zero()

    def remettre_a_zero(self):
        """Nouvelle session : on efface tout."""
        self.point_precedent = None     # (t, x, y) du dernier point accepté
        self.passages = []              # liste de (heure du passage, suspect ?)
        self.temps_tours = []
        self.points_utilises = 0
        self.points_sans_fix = 0
        self.sauts_gps = 0
        self.rejets_consecutifs = 0

    def ajouter_point(self, t, lat, lon, fix_ok=True):
        """À appeler pour chaque nouvelle position GPS.

        Renvoie None, ou un dictionnaire :
          {"type": "depart", "temps_passage": ..., "suspect": ...}
          {"type": "tour", "numero": ..., "temps_tour": ..., "temps_passage": ..., "suspect": ...}
        """
        # 1) Pas de signal GPS : on ignore le point
        if not fix_ok or math.isnan(lat) or math.isnan(lon):
            self.points_sans_fix += 1
            return None

        x, y = gps_vers_metres(lat, lon, self.lat0, self.lon0)
        precedent = self.point_precedent

        # Tout premier point : on le garde comme référence
        if precedent is None:
            self.point_precedent = (t, x, y)
            self.points_utilises += 1
            return None

        t1, x1, y1 = precedent

        # 2) Doublon ou message arrivé dans le désordre
        if t <= t1:
            return None

        # 3) Saut GPS : le trike n'a pas pu aller si loin en si peu de temps.
        #    Sécurité : après 5 rejets d'affilée, c'est sans doute l'ancien point
        #    qui était faux -> on repart du nouveau.
        distance = math.hypot(x - x1, y - y1)
        if distance > self.vitesse_max * (t - t1) + self.marge_bruit and self.rejets_consecutifs < 5:
            self.sauts_gps += 1
            self.rejets_consecutifs += 1
            return None
        self.rejets_consecutifs = 0
        self.point_precedent = (t, x, y)
        self.points_utilises += 1

        # 4) Le trajet depuis le point précédent coupe-t-il la ligne ?
        croisement = croise_la_ligne((x1, y1), (x, y), self.a, self.b)
        if croisement is None:
            return None
        f, sens = croisement
        if self.sens_voulu != 0 and sens != self.sens_voulu:
            return None                                       # mauvais sens

        t_passage = t1 + f * (t - t1)                         # instant exact (interpolation)
        if self.passages and t_passage - self.passages[-1][0] < self.temps_min_tour:
            return None                                       # anti-rebond

        suspect = (t - t1) > self.trou_max                    # passage pendant une coupure GPS ?
        self.passages.append((t_passage, suspect))

        if len(self.passages) == 1:
            return {"type": "depart", "temps_passage": t_passage, "temps_total": 0.0, "suspect": suspect}

        temps_tour = t_passage - self.passages[-2][0]
        temps_total = t_passage - self.passages[0][0]
        self.temps_tours.append(temps_tour)
        return {"type": "tour", "numero": len(self.temps_tours), "temps_tour": temps_tour,
                "temps_passage": t_passage, "temps_total": temps_total, "suspect": suspect}

    def resultat(self):
        """Résumé de la session (pour l'affichage ou l'API web)."""
        p = self.passages
        return {
            "depart": p[0][0] if p else None,
            "tours": len(self.temps_tours),
            "temps_tours": [round(x, 2) for x in self.temps_tours],
            "tours_suspects": [n for n in range(1, len(p)) if p[n][1]],
            "meilleur": round(min(self.temps_tours), 2) if self.temps_tours else None,
            "dernier": round(self.temps_tours[-1], 2) if self.temps_tours else None,
            "temps_total": round(p[-1][0] - p[0][0], 2) if p else None,
            "points_utilises": self.points_utilises,
            "points_sans_fix": self.points_sans_fix,
            "sauts_gps_ignores": self.sauts_gps,
        }
