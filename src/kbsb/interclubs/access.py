# copyright Ruben Decrop 2012 - 2026
# copyright Chessdevil Consulting 2015 - 2026

import logging

from reddevil.core import RdBadRequest

from kbsb.core.odoo import odoo_interclubadmin

logger = logging.getLogger(__name__)


async def clb_isInterclubadmin(idclub: int, idmember: int, idbel: int) -> bool:
    """
    checks if a member has interclubadmin rights for a club
    """
    logger.info(f"clb_isInterclubadmin {idclub} {idmember} {idbel}")
    # idbel is coming from client, idmember from the token
    logger.info(f"idmember type: {idmember.__class__}")
    logger.info(f"idbel type: {idbel.__class__}")
    if not idmember:
        logger.info("member is 0")
        raise RdBadRequest(description="InvalidMember")
    if idmember != idbel:
        logger.info("member is not the one that is logged in")
        raise RdBadRequest(description="InvalidMember")
    return await odoo_interclubadmin(idmember, idclub)
