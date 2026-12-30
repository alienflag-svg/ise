class Chapter:
    def __init__(self, name):
        self.name = name
        self.before = None      # A.Block
        self.template = None    # A.Template
        self.after = None       # A.Block
        self.before_src = ""
        self.after_src = ""
        self.template_src = ""
        self.line = 0
        self.before_line = 0
        self.template_line = 0
        self.after_line = 0
        self.is_system = False

    def __repr__(self):
        return f"<Chapter #{self.name}>"