from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import ProjectRoom, Message, File, Task

admin.site.register(ProjectRoom)
admin.site.register(Message)
admin.site.register(File)
admin.site.register(Task)
