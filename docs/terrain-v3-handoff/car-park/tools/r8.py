import sys
exec(open(__file__.replace('r8.py','r1.py'),encoding='utf-8').read().split("s=open(B+'corridors.py'")[0])
ed('ground.py',('''        if patch and len(lines) and not self.brinks.is_empty:
            # (A line there is the wall's top or its foot: never both sides' height.)
            k = np.flatnonzero(shapely.dwithin(self.brinks, shapely.points(lines[:, :2]), 0.3))
            lines = np.delete(lines, k[np.abs(patch(lines[k, :2]) - lines[k, 2]) > 1.0], axis=0)
''','''        told_ = good | soft
        if len(lines) and told_.any() and not self.brinks.is_empty:
            # (A line there is the wall's top or its foot, never both sides' height: this land's
            # is the one that is near what LiDAR, or a pin, has of it.)
            k = np.flatnonzero(shapely.dwithin(self.brinks, shapely.points(lines[:, :2]), 0.3))
            d, i = cKDTree(xy[told_]).query(lines[k, :2], k=min(6, int(told_.sum())))
            z = np.where(soft, pz, lidar.at(xy))[told_][i.reshape(len(k), -1)]
            lines = np.delete(lines, k[(d.reshape(len(k), -1)[:, 0] < 6) & (np.abs(np.median(z, 1) - lines[k, 2]) > 1.0)], axis=0)
'''),
('''what one stands on over a
        building (`corridors.raised`), where both sides' heights are told (`patches`)."""''','''what one stands on over a
        building (`corridors.raised`)."""'''))
