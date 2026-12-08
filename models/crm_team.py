"""Equipo de ventas de un concesionario."""
from odoo import fields, models


class CrmTeam(models.Model):
    """Equipo de ventas (`crm.team`): el de un concesionario apunta a su empresa.

    Se crea solo al marcar la empresa como concesionario (res.partner._concesionario_crear_equipo()). Su líder
    estándar (`user_id`) es el usuario administrador del concesionario y sus miembros, los vendedores. Un equipo
    sin empresa es un equipo interno.
    """
    _inherit = 'crm.team'

    concesionario_id = fields.Many2one(
        'res.partner', string='Concesionario', index=True, tracking=True, ondelete='restrict',
        domain=[('es_concesionario', '=', True)],
        help='Empresa del concesionario al que pertenece este equipo. Vacío en los equipos internos.')

    _concesionario_unico = models.Constraint(
        'unique(concesionario_id)',
        'Ese concesionario ya tiene su equipo de ventas.',
    )
