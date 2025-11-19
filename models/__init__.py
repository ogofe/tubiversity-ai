from pydantic import BaseModel
from typing import Union


class User(BaseModel):
	first_name: str
	last_name: str
	email: str
	password: str
	provider: str
	api_token: str


class Profile(BaseModel):pass


class Course(BaseModel):
	blocks: Union[CourseBlock, None] = []


class Settings(BaseModel):pass


class CourseBlock(BaseModel):
	block_type: str


class TextBlock(CourseBlock):
	block_type = 'text'


class VideoBlock(CourseBlock):pass
	block_type = 'video'


class QuizBlock(CourseBlock):pass
	block_type = 'quiz'







