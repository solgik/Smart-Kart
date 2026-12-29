


# from tkinter import *
# from tkinter.messagebox import showinfo
# def a():
#     id=idshuru.get()
#     pw=pwshuru.get()
#     if id=='admin' and pw=='1234':
#         showinfo ('알림','로그인 성공')
#     else:
#         showinfo ('로그인 실패') 
# def b():
#     root.destroy()
# root=Tk()
# root.title('로그인')
# root.geometry('400x300')
# frame=Frame(root)
# frame.pack(pady=80)
# Label(frame,text='아이디').grid(row=0,column=0)
# Label(frame,text='비밀번호').grid(row=1,column=0)
# idshuru=Entry(frame)
# idshuru.grid(row=0,column=1)
# pwshuru=Entry(frame)
# pwshuru.grid(row=1,column=1)
# Button(frame,text='로그인',command=a).grid(row=2,column=0)
# Button(frame,text='종료',command=b).grid(row=2,column=1)
# root.mainloop()



# class Employee:
#     def __init__(self,name):
#         self.__name=name
#     def getName(self):
#         return self.__name
# class TemporaryWorker(Employee):
#     def __init__(self,name,pay,time):
#         super().__init__(name)
#         self.__pay=pay
#         self.__time=time
#     def getPay(self):
#         return self.__pay * self.__time
#     def getTime(self):
#         return self.__time
#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'
# class Permanent(Employee):
#     def __init__(self,name,pay):
#         super().__init__(name)
#         self.__pay=pay
#     def getPay(self):
#         return self.__pay
# class SalesWorker(Permanent):
#     def __init__(self,name,pay,bonus):
#         super().__init__(name,pay)
#         self.__bonus=bonus
#     def getPay(self):
#         return super().getPay()+self.__bonus
#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'
# class ForeignSalesWorker(SalesWorker):
#     def __init__(self,name,pay,bonus,grade):
#         super().__init__(name,pay,bonus)
#         self.__grade=grade
#     def getPay(self):
#         if self.__grade=='A':
#             return super().getPay()*1.3
#         elif self.__grade=='B':
#             return super().getPay()*1.2
#         elif self.__grade=='C':
#             return super().getPay()*1.1
#         else:
#             return super().getPay()
#     def getGrade(self):
#         return self.__grade
#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'
# a=ForeignSalesWorker('Hong',1000,100,'A')
# b=ForeignSalesWorker('Yoon',1000,100,'B')
# c=ForeignSalesWorker('Jung',1000,100,'C')

# print(a)
# print(b)
# print(c)




# from abc import ABC,abstractmethod

# class Employee(ABC):
#     def __init__(self,name):
#         self.__name=name
#     def getName(self):
#         return self.__name
#     @abstractmethod
#     def getPay(self):
#         pass
# class TemporaryWorker(Employee):
#     def __init__(self,name,pay,time):
#         super().__init__(name)
#         self.__pay=pay
#         self.__time=time
#     def getPay(self):
#         return self.__pay * self.__time
#     def getTime(self):
#         return self.__time
#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'
# class Permanent(Employee):
#     def __init__(self,name,pay):
#         super().__init__(name)
#         self.__pay=pay
#     def getPay(self):
#         return self.__pay
# class SalesWorker(Permanent):
#     def __init__(self,name,pay,bonus):
#         super().__init__(name,pay)
#         self.__bonus=bonus
#     def getPay(self):
#         return super().getPay()+self.__bonus
#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'
# class ForeignSalesWorker(SalesWorker):
#     def __init__(self,name,pay,bonus,grade):
#         super().__init__(name,pay,bonus)
#         self.__grade=grade
#     def getPay(self):
#         if self.__grade=='A':
#             return super().getPay()*1.3
#         elif self.__grade=='B':
#             return super().getPay()*1.2
#         elif self.__grade=='C':
#             return super().getPay()*1.1
#         else:
#             return super().getPay()
#     def getGrade(self):
#         return self.__grade
#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'
# a=ForeignSalesWorker('Hong',1000,100,'A')
# b=ForeignSalesWorker('Yoon',1000,100,'B')
# c=ForeignSalesWorker('Jung',1000,100,'C')

# print(a)
# print(b)
# print(c)



# from abc import ABC,abstractmethod

# class Employee(ABC):
#     def __init__(self,name):
#         self.__name=name

#     def getName(self):
#         return self.__name

#     @abstractmethod
#     def getPay(self):
#         pass

#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'


# class TemporaryWorker(Employee):
#     def __init__(self,name,pay,time):
#         super().__init__(name)
#         self.__pay=pay
#         self.__time=time

#     def getPay(self):
#         return self.__pay*self.__time

#     def getTime(self):
#         return self.__time


# class Permanent(Employee):
#     def __init__(self,name,pay):
#         super().__init__(name)
#         self.__pay=pay

#     def getPay(self):
#         return self.__pay


# class SalesWorker(Permanent):
#     def __init__(self,name,pay,bonus):
#         super().__init__(name,pay)
#         self.__bonus=bonus

#     def getPay(self):
#         return super().getPay()+self.__bonus


# class ForeignSalesWorker(SalesWorker):
#     def __init__(self,name,pay,bonus,grade):
#         super().__init__(name,pay,bonus)
#         self.__grade=grade

#     def getPay(self):
#         if self.__grade=='A':
#             return super().getPay()*1.3
#         elif self.__grade=='B':
#             return super().getPay()*1.2
#         elif self.__grade=='C':
#             return super().getPay()*1.1
#         else:
#             return super().getPay()

#     def getGrade(self):
#         return self.__grade


# class EmployeeManager:
#     def __init__(self):
#         self.__employees=[]

#     def addEmployee(self,employee):
#         self.__employees.append(employee)

#     def showAll(self):
#         for i in self.__employees:
#             print(i)

#     def showTotalPay(self):
#         total=0
#         for i in self.__employees:
#             total=total+i.getPay()
#         print('총급여=',total)


# manager=EmployeeManager()

# manager.addEmployee(Permanent('Kim',1000))
# manager.addEmployee(TemporaryWorker('Park',10,30))
# manager.addEmployee(SalesWorker('Lee',800,300))
# manager.addEmployee(ForeignSalesWorker('Hong',1000,100,'A'))

# manager.showAll()
# manager.showTotalPay()









# from abc import ABC,abstractmethod
# class Employee(ABC):
#     def __init__(self,name):
#         self.__name=name
#     def getName(self):
#         return self.__name
#     @abstractmethod
#     def getPay(self):
#         pass
#     def __str__(self):
#         return f'이름={self.getName()}\n급여={self.getPay()}'
# class Permanent(Employee):
#     def __init__(self,name,pay):
#         super().__init__(name)
#         self.__pay=pay
#     def getPay(self):
#         return self.__pay
# class TemporaryWorker(Employee):
#     def __init__(self,name,pay,time):
#         super().__init__(name)
#         self.__pay=pay
#         self.__time=time
#     def getTime(self):
#         return self.__time
#     def getPay(self):
#         return self.__pay*self.__time
# class SalesWorker(Permanent):
#     def __init__(self,name,pay,bonus):
#         super().__init__(name,pay)
#         self.__bonus=bonus
#     def getBonus(self):
#         return self.__bonus
#     def getPay(self):
#         return super().getPay()+self.__bonus
# class ForeignSalesWorker(SalesWorker):
#     def __init__(self,name,pay,bonus,grade):
#         super().__init__(name,pay,bonus)
#         self.__grade=grade
#     def getGrade(self):
#         return self.__grade
#     def getPay(self):
#         if self.__grade=='A':
#             return super().getPay()*1.3
#         elif self.__grade=='B':
#             return super().getPay()*1.2
#         elif self.__grade=='C':
#             return super().getPay()*1.1
#         else:
#             return super().getPay()
# class EmployeeManager:
#     def __init__(self):
#         self.__employees=[]
#     def addEmployee(self,employee):
#         self.__employees.append(employee)
#     def showAll(self):
#         for i in self.__employees:
#             print(i)
#     def showTotalPay(self):
#         total=0
#         for i in self.__employees:
#             total=total+i.getPay()
#         print('총급여=',total)
# manager=EmployeeManager()

# manager.addEmployee(Permanent('Kim',2000))
# manager.addEmployee(TemporaryWorker('Lee',20,40))
# manager.addEmployee(SalesWorker('Park',1500,500))
# manager.addEmployee(ForeignSalesWorker('Hong',1000,300,'B'))

# manager.showAll()
# manager.showTotalPay()



# from abc import ABC,abstractmethod
# class Employee(ABC):
#     def __init__(self,name):
#         self.__name=name
#     def getName(self):
#         return self.__name
#     @abstractmethod
#     def getPay(self):
#         pass
#     def __str__(self):
#         return f'mingzi={self.getName()}\ngongzi={self.getPay()}'
# class Permanent(Employee):
#     def __init__(self,name,pay):
#         super().__init__(name)
#         self.__pay=pay
#     def getPay(self):
#         return self.__pay
# class TemporaryWorker(Employee):
#     def __init__(self,name,pay,time):
#         super().__init__(name)
#         self.__pay=pay
#         self.__time=time
#     def getTime(self):
#         return self.__time
#     def getPay(self):
#         return self.__pay*self.getTime()
# class SalesWorker(Permanent):
#     def __init__(self,name,pay,bonus):
#         super().__init__(name,pay)
#         self.__bonus=bonus
#     def getBonus(self):
#         return self.__bonus
#     def getPay(self):
#         return super().getPay()+self.getBonus()
# class ForeignSalesWorker(SalesWorker):
#     def __init__(self,name,pay,bonus,grade):
#         super().__init__(name,pay,bonus)
#         self.__grade=grade
#     def getGrade(self):
#         return self.__grade
#     def getPay(self):
#         if self.getGrade()=='A':
#             return super().getPay()*1.3
#         elif self.getGrade()=='B':
#             return super().getPay()*1.2
#         elif self.getGrade()=='C':
#             return super().getPay()*1.1
#         else:
#             return self.getPay()
# class EmployeeManager:
#     def __init__(self):
#         self.__employees=[]
#     def addEmployee(self,employee):
#         self.__employees.append(employee)
#     def showAll(self):
#         for i in self.__employees:
#             print(i)
#     def showTotalPay(self):
#         total=0
#         for i in self.__employees:
#             total=total+i.getPay()
#         print ('dengyu=',total)



from tkinter import *
from tkinter.messagebox import showinfo
def a():
    id=idshuru.get()
    mm=mmshuru.get()
    if id=='111' and mm=='222':
        showinfo('11','111')
    else:
        showinfo('22','222')
root=Tk()
root.title('aaa')
root.geometry('400x300')
frame=Frame(root)
frame.pack(pady=80)
Label(frame,text='id').grid(row=0,column=0)
Label(frame,text='mm').grid(row=1,column=0)
idshuru=Entry(frame)
idshuru.grid(row=0,column=1)
mmshuru=Entry(frame)
mmshuru.grid(row=1,column=1)
Button(frame,text='queding',command=a).grid(row=2,column=0)
root.mainloop()
