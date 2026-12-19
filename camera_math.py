# ##### BEGIN GPL LICENSE BLOCK #####
#
#  Copyright © 2021 Christian Stolze
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
# ##### END GPL LICENSE BLOCK #####

# MODULE DESCRIPTION:
# ++++++++++++++++++++++++++++++++++++++++++++++++++++++++
# Shared multi-view camera path and optical transform calculations
# for quilt rendering, live lightfield viewport, hologram preview,
# and 3D viewport frustum visualization.

from math import cos, radians, sin
from mathutils import Matrix, Vector


def compute_view_camera_params(
	view,
	total_views,
	view_cone,
	focal_distance,
	depthiness=100.0,
	camera_arc=0.0,
	use_rotation=True,
):
	"""
	Compute camera-local position, yaw rotation, focal distance, and matrices
	for a single view in the Looking Glass multi-view camera rig.

	Coordinate system (Blender camera local space):
	  +X = right, +Y = up, -Z = forward (optical axis).
	  Center focal point is at (0, 0, -focal_distance).

	Parameters:
	  view           : int   - 0-based view index
	  total_views    : int   - total number of views in the quilt
	  view_cone      : float - native Looking Glass viewing cone in degrees
	  focal_distance : float - distance from base camera to focal plane
	  depthiness     : float - percentage of view_cone (100% = native 1:1 depth)
	  camera_arc     : float - percentage of circular arc curvature
	                           (0% = straight line, 100% = circular arc around focal point)
	  use_rotation   : bool  - True: rotate camera to look at center focal point
	                           False: legacy parallel frustum shift (only when camera_arc == 0)
	"""
	if total_views <= 1:
		t = 0.0
	else:
		t = 0.5 - view / (total_views - 1)

	effective_cone = view_cone * (depthiness / 100.0)
	theta = t * radians(effective_cone)

	# Clamp arc factor to [0, 1] (0% = straight line, 100% = circular arc around focal point)
	arc_factor = max(0.0, min(1.0, camera_arc / 100.0))

	# Any curved arc requires camera rotation to maintain the center focal point
	if arc_factor > 0.0:
		use_rotation = True

	D = focal_distance
	if D <= 0.0 or theta == 0.0:
		return {
			'theta': 0.0,
			'local_pos': Vector((0.0, 0.0, 0.0)),
			'yaw': 0.0,
			'distance': D,
			'linear_offset': 0.0,
			'use_rotation': use_rotation,
			'local_matrix': Matrix.Identity(4),
			'local_matrix_inv': Matrix.Identity(4),
		}

	# Distance from the center focal point (0, 0, -D) along the ray at angle theta:
	# - Circular arc (arc_factor == 1.0): r_arc = D
	# - Straight line (arc_factor == 0.0): r_line = D / cos(theta)
	if arc_factor >= 1.0:
		r = D
	else:
		# Guard against cos(theta) -> 0 near +/-90 deg when using a linear component
		max_line_angle = radians(85.0)
		if abs(theta) > max_line_angle:
			theta = max(-max_line_angle, min(max_line_angle, theta))
		r_line = D / cos(theta)
		r = (1.0 - arc_factor) * r_line + arc_factor * D

	# Camera position in base-camera local space along the ray from (0, 0, -D)
	x = -r * sin(theta)
	y = 0.0
	z = -D + r * cos(theta)

	# Rotate around local +Y axis by -theta so local -Z points directly at (0, 0, -D)
	yaw = -theta if use_rotation else 0.0

	local_pos = Vector((x, y, z))
	local_matrix = Matrix.Translation(local_pos) @ Matrix.Rotation(yaw, 4, 'Y')
	local_matrix_inv = Matrix.Rotation(-yaw, 4, 'Y') @ Matrix.Translation(-local_pos)

	# Legacy horizontal offset (equals D * tan(theta) when arc_factor == 0)
	linear_offset = -x

	return {
		'theta': theta,
		'local_pos': local_pos,
		'yaw': yaw,
		'distance': r,
		'linear_offset': linear_offset,
		'use_rotation': use_rotation,
		'local_matrix': local_matrix,
		'local_matrix_inv': local_matrix_inv,
	}


def compute_camera_path_points(
	view_cone,
	focal_distance,
	depthiness=100.0,
	camera_arc=0.0,
	segments=24,
):
	"""
	Compute camera-local 3D points along the multi-view camera path for
	viewport visualization in FrustumRenderer.

	Returns a list of (x, y, z) tuples from view 0 to view segments.
	"""
	total = max(2, segments + 1)
	points = []
	for i in range(total):
		params = compute_view_camera_params(
			view=i,
			total_views=total,
			view_cone=view_cone,
			focal_distance=focal_distance,
			depthiness=depthiness,
			camera_arc=camera_arc,
			use_rotation=True,
		)
		pos = params['local_pos']
		points.append((pos.x, pos.y, pos.z))
	return points
