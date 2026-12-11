"""19.0.1.2.0: los vendedores y líderes de un concesionario pasan a ser contactos de la empresa.

A los usuarios internos que pertenecen a un concesionario por su equipo de ventas, y cuyo contacto no cuelga de
ninguna empresa, se les cuelga el contacto de la del concesionario (res.users._concesionario_colgar_de_la_empresa()).
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    colgados = env['res.users'].search([('share', '=', False)])._concesionario_colgar_de_la_empresa()
    _logger.info("Concesionarios: %s contacto(s) de vendedores pasan a su concesionario", len(colgados))
