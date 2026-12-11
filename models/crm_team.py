"""Equipo de ventas de un concesionario.

Cambiar el líder, los miembros o el concesionario de un equipo cambia a qué concesionario pertenece un usuario
(res.users._concesionarios()): se vacía la caché, porque Odoo guarda el dominio ya evaluado de las ir.rule y una
regla puede usar esa pertenencia.
"""
from odoo import api, fields, models

## Campos del equipo que cambian la pertenencia de sus usuarios.
CAMPOS_PERTENENCIA = ('user_id', 'concesionario_id', 'active')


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

    def write(self, vals):
        """Escribe; si cambia el líder, el concesionario o el estado del equipo, se recalculan las reglas y el
        contacto del líder pasa a ser contacto del concesionario (res.users._concesionario_colgar_de_la_empresa()).

        @param vals Valores a escribir.
        @return True.
        """
        antes = {equipo: (equipo.user_id | equipo.member_ids, equipo.concesionario_id) for equipo in self} \
            if any(campo in vals for campo in CAMPOS_PERTENENCIA) else {}
        res = super().write(vals)
        if any(campo in vals for campo in CAMPOS_PERTENENCIA):
            self.env.registry.clear_cache()
            for usuarios, concesionario in antes.values():
                usuarios._concesionario_descolgar_de(concesionario)  # el líder anterior, o el equipo archivado
        if vals.get('user_id') or vals.get('concesionario_id'):
            (self.user_id | self.member_ids)._concesionario_colgar_de_la_empresa()
        return res


class CrmTeamMember(models.Model):
    """Miembro de un equipo de ventas: sumarlo o sacarlo cambia a qué concesionario pertenece. Al sumarlo, su
    contacto pasa a ser contacto del concesionario (res.users._concesionario_colgar_de_la_empresa())."""
    _inherit = 'crm.team.member'

    @api.model_create_multi
    def create(self, vals_list):
        """@param vals_list Lista de diccionarios de valores.
        @return Las membresías creadas."""
        miembros = super().create(vals_list)
        self.env.registry.clear_cache()
        miembros.user_id._concesionario_colgar_de_la_empresa()
        return miembros

    def write(self, vals):
        """@param vals Valores a escribir.
        @return True."""
        antes = [(m.user_id, m.crm_team_id.concesionario_id) for m in self.sudo()]
        res = super().write(vals)
        self.env.registry.clear_cache()
        if any(campo in vals for campo in ('user_id', 'crm_team_id', 'active')):
            for usuario, concesionario in antes:
                usuario._concesionario_descolgar_de(concesionario)
        if vals.get('user_id') or vals.get('crm_team_id') or vals.get('active'):
            self.filtered('active').user_id._concesionario_colgar_de_la_empresa()
        return res

    def unlink(self):
        """@return True."""
        antes = [(m.user_id, m.crm_team_id.concesionario_id) for m in self.sudo()]
        res = super().unlink()
        self.env.registry.clear_cache()
        for usuario, concesionario in antes:
            usuario._concesionario_descolgar_de(concesionario)
        return res
