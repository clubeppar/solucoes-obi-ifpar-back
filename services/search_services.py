from dtos.validate_search_dto import ValidateSearchDTO
from services import answers_data

def search_by_year(data: dict, year: str) -> dict[str, dict]:
    if year in data:
        return {year: data[year]}
    return {}

def search_by_phase(data: dict, phase: str) -> dict[str, dict]:
    result = {}

    for year, year_data in data.items():
        if phase in year_data:
            result[year] = {phase: year_data[phase]}
            
    return result

def search_by_level(data: dict, level: str) -> dict[str, dict]:
    result = {}
    
    for year, year_data in data.items():
        for phase, phase_data in year_data.items():
            if level in phase_data:
                if year not in result:
                    result[year] = {}
                if phase not in result[year]:
                    result[year][phase] = {}

                result[year][phase][level] = phase_data[level]
    
    return result
    
def search_by_problem(data: dict, problem: str) -> dict[str, dict]:
    result = {}
    
    for year, year_data in data.items():
        for phase, phase_data in year_data.items():
            for level, level_data in phase_data.items():
                for prob in level_data:
                    if problem == prob[:len(problem)]:
                        if year not in result:
                            result[year] = {}
                        if phase not in result[year]:
                            result[year][phase] = {}
                        if level not in result[year][phase]:
                            result[year][phase][level] = {}
                        
                        result[year][phase][level][prob] = level_data[prob]
    
    return result

def search(data: ValidateSearchDTO) -> dict:
    json_data = answers_data.get_data(required=False)

    if data.year:
        json_data = search_by_year(json_data, data.year)
    if data.phase:
        json_data = search_by_phase(json_data, data.phase)
    if data.level:
        json_data = search_by_level(json_data, data.level)
    if data.problem:
        json_data = search_by_problem(json_data, data.problem)

    return {"data": json_data}
