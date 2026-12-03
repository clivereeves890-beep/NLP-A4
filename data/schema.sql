-- 2.1 模拟企业数据库：三张典型企业表
-- 数据由 database.py 以确定性规则生成，重建结果可复现。

-- 部门表
CREATE TABLE departments (
    dept_id INT PRIMARY KEY,
    dept_name VARCHAR(50) NOT NULL,
    manager_id INT,
    location VARCHAR(50)
);

-- 员工表
CREATE TABLE employees (
    emp_id INT PRIMARY KEY,
    emp_name VARCHAR(50) NOT NULL,
    dept_id INT,
    job_title VARCHAR(50),
    salary DECIMAL(10,2),
    hire_date DATE,
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

-- 销售业绩表
CREATE TABLE sales_performance (
    record_id INT PRIMARY KEY,
    emp_id INT,
    quarter VARCHAR(10),
    sales_amount DECIMAL(12,2),
    client_count INT,
    FOREIGN KEY (emp_id) REFERENCES employees(emp_id)
);
