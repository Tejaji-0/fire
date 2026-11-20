"""Road and transportation features."""

import numpy as np
import pandas as pd


class RoadFeatures:
    """Calculate road proximity features."""
    
    def distance_to_nearest_road(self, lat, lon, roads_gdf):
        """Calculate distance to nearest road."""
        from shapely.geometry import Point
        from scipy.spatial import cKDTree
        
        point = Point(lon, lat)
        road_points = np.array([(geom.coords[0][0], geom.coords[0][1]) 
                                for geom in roads_gdf.geometry])
        
        tree = cKDTree(road_points)
        dist, _ = tree.query([lon, lat])
        
        return dist
    
    def road_density_in_radius(self, center, radius_km, roads_gdf):
        """Calculate road density within radius."""
        from shapely.geometry import Point
        
        center_point = Point(center)
        buffer = center_point.buffer(radius_km / 111.0)
        
        roads_in_buffer = roads_gdf[roads_gdf.intersects(buffer)]
        total_length = roads_in_buffer.geometry.length.sum()
        
        return total_length
    
    def power_line_proximity(self, lat, lon, power_lines):
        """Distance to nearest power line."""
        return self.distance_to_nearest_road(lat, lon, power_lines)
