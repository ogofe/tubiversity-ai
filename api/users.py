from fastapi.routing import APIRouter

router = APIRouter(tags=['Users'])

@router.get('/', summary='User\'s List', description='List all users')
def get_users():
    """
    Retrieve a list of users
    """
    return {'users': []}

