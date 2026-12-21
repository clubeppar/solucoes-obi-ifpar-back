from flask import Blueprint, request
from services.navigation_services import nav_tree, nav_years, nav_phases, nav_levels, nav_problems, nav_problem

nav_BP = Blueprint("nav", __name__, url_prefix="/nav")

@nav_BP.route("/tree", methods=["GET"])
def get_tree():
    """
    Returns all the years, phases, levels and problems at once, so the client
    can navigate without new requests.

    :query string version: (optional) version the client already has cached.
                           If it is the current one, ``tree`` is omitted and
                           ``unchanged`` is true

    :status 200: Returns the version and the tree

    :>json string version: Hash of the current data, use it to cache the tree
    :>json boolean unchanged: Whether the given ``version`` is still the current one
    :>json array tree: (only when ``unchanged`` is false) list of
                       ``{year, phases: [{phase, levels: [{level, problems: [{name, available, pdf}]}]}]}``,
                       ``pdf`` is the url of the exam PDF or null,
                       years in descending order
    """
    return nav_tree(request.args.get("version"))

@nav_BP.route("/years", methods=["GET"])
def get_years():
    """
    :status 200: Returns list of the avaliable years stored in the server
    """
    return nav_years()

@nav_BP.route("/years/<string:year>/phases", methods=["GET"])
def get_phases(year: str):
    """
    :param string year: Year to lookup the phases for

    :status 200: Returns list of the avaliable phases for the given year stored
                 in the server as well as the year given
    :status 400: Year was invalid
    :status 404: Year was not found in server

    :>json string ano: Year provided
    :>json array fases: Array of avaliable phases
    """
    return nav_phases(year)

@nav_BP.route("/years/<string:year>/phases/<string:phase>/levels", methods=["GET"])
def get_levels(year: str, phase: str):
    """
    :param string year: Year to lookup the levels for
    :param string phase: Phase to lookup the levels for

    :status 200: Returns list of the avaliable levels for the given year and
                 phase stored in the server as well as the year and phase given
    :status 400: Year or phase was invalid
    :status 404: Year or phase was not found in server

    :>json string ano: Year provided
    :>json string fase: Phase provided
    :>json array niveis: Array of avaliable levels
    """
    return nav_levels(year, phase)


@nav_BP.route("/years/<string:year>/phases/<string:phase>/levels//problems", methods=["GET"], defaults={"level": ""})
@nav_BP.route("/years/<string:year>/phases/<string:phase>/levels/<string:level>/problems", methods=["GET"])
def get_problems(year: str, phase: str, level: str):
    """
    :param string year: Year to lookup the problems for
    :param string phase: Phase to lookup the problems for
    :param string level: Level to lookup the problems for

    :status 200: Returns list of the avaliable problems for the given year,
                 phase and level stored in the server as well as the year,
                 phase and level given
    :status 400: Year, phase or level was invalid
    :status 404: Year, phase or level was not found in server

    :>json string ano: Year provided
    :>json string fase: Phase provided
    :>json string nivel: Level provided
    :>json array questoes: Array of avaliable problems (string name and boolean flag)
    """
    return nav_problems(year, phase, level)

@nav_BP.route("/years/<string:year>/phases/<string:phase>/levels//problems/<string:problem>", methods=["GET"], defaults={"level": ""})
@nav_BP.route("/years/<string:year>/phases/<string:phase>/levels/<string:level>/problems/<string:problem>", methods=["GET"])
def get_specific_problem(year: str, phase: str, level: str, problem: str):
    """
    :param string year: Year to lookup the problems for
    :param string phase: Phase to lookup the problems for
    :param string level: Level to lookup the problems for
    :param string problem: Problem to lookup the problems for

    :status 200: Returns list of the avaliable problems for the given year,
                 phase, level and problem stored in the server as well as the
                 year, phase, level and problem given
    :status 400: Year, phase or level was invalid
    :status 404: Year, phase, level or problem was not found in server

    :>json string ano: Year provided
    :>json string fase: Phase provided
    :>json string nivel: Level provided
    :>json string url: Url for the answer zip stored at the obi website
    :>json boolean flag: Whether the server has the problem avaliable or not
    :>json string pdf: Url of the exam PDF at the obi website (null if not found)
    """
    return nav_problem(year, phase, level, problem)
