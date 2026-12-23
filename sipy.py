"""!
SiPy: Statistics in Python

Date created: 9th September 2022

License: GNU General Public License version 3 for academic or 
not-for-profit use only

SiPy package is free software: you can redistribute it and/or 
modify it under the terms of the GNU General Public License as 
published by the Free Software Foundation, either version 3 of the 
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <http://www.gnu.org/licenses/>.
"""
import datetime
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time
import traceback
import warnings

warnings.filterwarnings("ignore")

import numpy
import pandas as pd

from libsipy.interpreter import (
    CommandExecutionError,
    CommandParseError,
    SiPyInterpreterError,
    TerminationRequest,
    UnknownCommandError,
    is_termination_command,
    parse_command,
)
import libsipy
import libsipy.python_adapters
import sipy_info
import sipy_plugins
from sipy_pm import PluginManager


class SiPy_Shell(object):
    """!
    Command-line shell for SiPy.
    """
    def __init__(self):
        """!
        Initialization method.
        """
        self.count = 1
        self.data = {}
        self.environment = {"cwd": os.getcwd(),
                            "julia_exe": libsipy.utils.find_julia_executable(),
                            "plugin_directory": "sipy_plugins",
                            "plugin_system": True,
                            "plugin_suppress": True,
                            "prompt": ">>>",
                            "python_exe": sys.executable,
                            "rscript_exe": libsipy.utils.find_R_executable(),
                            "separator": ",",
                            "sipy_directory": os.getcwd(),
                            "timing": False,
                            "verbosity": 0}
        sipy_dir = Path(self.environment["sipy_directory"]).resolve()
        python_path = Path(self.environment["python_exe"]).resolve()
        if sipy_dir in python_path.parents: self.environment["python_mode"] = "embedded"
        else: self.environment["python_mode"] = "external"
        if self.environment["julia_exe"] is None:
            self.environment["julia_mode"] = "unavailable"
        else:
            julia_path = Path(self.environment["julia_exe"]).resolve()
            if sipy_dir in julia_path.parents: self.environment["julia_mode"] = "embedded"
            else: self.environment["julia_mode"] = "external"
        if self.environment["rscript_exe"] is None:
            self.environment["rscript_mode"] = "unavailable"
        else:
            rscript_path = Path(self.environment["rscript_exe"]).resolve()
            if sipy_dir in rscript_path.parents: self.environment["rscript_mode"] = "embedded"
            else: self.environment["rscript_mode"] = "external"
        self.history = {}
        self.modules = [m for m in dir(libsipy) 
                        if m not in ['__builtins__', '__cached__', '__doc__', '__file__', '__loader__', '__name__', '__package__', '__path__', '__spec__']]
        self.result = {}
        # Transient structured envelopes (P17-03-I06); not persisted
        # in workspace save/load, empty after restart/load.
        self.structured_result = {}
        self.timestamp = {}
        # Plugin Manager Initialization
        self.sipy_pm = PluginManager(self.environment)
        try:
            self.available_plugins = [p[:-3] for p in os.listdir(os.sep.join([self.environment["sipy_directory"], self.environment["plugin_directory"]]))
                                      if p.endswith(".py")]
            self.available_plugins = [p for p in self.available_plugins
                                      if p not in ["__init__", "base_plugin", "sample_plugin"]]
        except:
            self.available_plugins = None
            self.environment["plugin_directory"] = ""
            self.environment["plugin_system"] = False
    
        # local find_executable removed; use module-level find_executable
        
    def formatExceptionInfo(self, maxTBlevel=10):
        """!
        Method to gather information about an exception raised. It is used to readout the exception messages and type of exception. This method takes a parameter, maxTBlevel, which is set to 10, which defines the maximum level of tracebacks to recall.
        
        This method is obtained from http://www.linuxjournal.com/article.php?sid=5821
        """
        cla, exc, trbk = sys.exc_info()
        excName = cla.__name__
        try: excArgs = exc.__dict__["args"]
        except KeyError: excArgs = "<no args>"
        excTb = traceback.format_tb(trbk, maxTBlevel)
        return (excName, excArgs, excTb)
        
    def header(self):
        """!
        Prints header, which is displayed at the start of the shell.
        """
        print(sipy_info.header)
        return None
    
    def do_citation(self):
        """!
        Prints citation information.
        """
        print(sipy_info.citations)
        return sipy_info.citations

    def do_copyright(self):
        """!
        Prints copyright statement.
        """
        print(sipy_info.copyright)
        return sipy_info.copyright
    
    def do_credits(self):
        """!
        Prints list of credits for SiPy development.
        """
        print(sipy_info.credits)
        return sipy_info.credits
        
    def do_license(self):
        """!
        Prints license statement.
        """
        print("")
        license = open("LICENSE", "r").readlines()
        license = [x[:-1] for x in license]
        for line in license: print(line)
        print("")
        return license
        
    def intercept_processor(self, statement):
        """!
        Method to intercept non-bytecode statements and channel to the appropriate handlers.
        
        @param statement String: command-line statement
        """
        if statement == "citation": return self.do_citation()
        if statement == "copyright": return self.do_copyright()
        if statement == "credits": return self.do_credits()
        if statement == "license": return self.do_license()
        
    def error_message(self, code, msg):
        """!
        Generic error code/message printer to display error/warning messages.
        
        @param code String: error/warning code to display
        @param msg String: error/warning message to display
        """
        print("%s: %s" % (str(code), str(msg)))

    def do_anova(self, operand, kwargs):
        """!
        Performs comparison of means for 2 or more samples.

        Commands: 
            anova 1way {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N>
            anova 1way {list|series|tuple|vector} data=<variable name 1>,<variable name 2>, ... ,<variable name N>

            anova 1way {dataframe|df|frame|table} wide <variable name>
            anova 1way {dataframe|df|frame|table} wide data=<variable name>

            anova rm {dataframe|df|frame|table} wide <variable name> [subject=<subject ID column>]
            anova rm {dataframe|df|frame|table} wide data=<variable name> [subject=<subject ID column>]

            anova kruskal {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N>
            anova kruskal {list|series|tuple|vector} data=<variable name 1>,<variable name 2>, ... ,<variable name N>
            anova kruskal {dataframe|df|frame|table} wide <variable name>
            anova kruskal {dataframe|df|frame|table} wide data=<variable name>

        @return: String containing results of command execution
        """
        data_type = operand[1].lower()
        if operand[0].lower() == "1way":
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    anova 1way {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N>
                    
                    Example:
                    let X1 be list 1,2,3,4,5,6
                    let X2 be list 2,3,4,5,6,7
                    let X3 be list 3,4,5,6,7,8
                    anova 1way list X1 X2 X3
                    """
                    data_values = [self.data[operand[i]] for i in range(2, len(operand))]
                else:
                    """
                    anova 1way {list|series|tuple|vector} data=<variable name 1>,<variable name 2>, ... ,<variable name N>
                    
                    Example:
                    let X1 be list 1,2,3,4,5,6
                    let X2 be list 2,3,4,5,6,7
                    let X3 be list 3,4,5,6,7,8
                    anova 1way list data=X1,X2,X3
                    """
                    data_list = kwargs["data"].split(self.environment["separator"])
                    data_values = [self.data[x.strip()] for x in data_list]
                result = libsipy.base.anova1way(data_values)
                retR = "F = %.3f; p-value = %s" % (result.statistic, result.pvalue)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    anova 1way {dataframe|df|frame|table} wide <variable name>

                    Example:
                    let X1 be list 1,2,3,4,5,6
                    let X2 be list 2,3,4,5,6,7
                    let z be dataframe X1:X1 X2:X2
                    anova 1way dataframe wide z
                    """
                    data_values = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns="all", rtype="list")
                else:
                    """
                    anova 1way {dataframe|df|frame|table} wide data=<variable name>

                    Example:
                    let X1 be list 1,2,3,4,5,6
                    let X2 be list 2,3,4,5,6,7
                    let z be dataframe X1:X1 X2:X2
                    anova 1way dataframe wide data=z
                    """
                    data_values = libsipy.data_wrangler.df_extract(df=self.data[kwargs["data"]], columns="all", rtype="list")
                result = libsipy.base.anova1way(data_values)
                retR = "F = %.3f; p-value = %s" % (result.statistic, result.pvalue)
        elif operand[0].lower() in ["kruskal"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    data_values = [self.data[operand[i]] for i in range(2, len(operand))]
                else:
                    data_list = kwargs["data"].split(self.environment["separator"])
                    data_values = [self.data[x.strip()] for x in data_list]
                result = libsipy.base.anovakruskal(data_values)
                retR = "H = %.3f; p-value = %s" % (result.statistic, result.pvalue)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    data_values = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns="all", rtype="list")
                else:
                    data_values = libsipy.data_wrangler.df_extract(df=self.data[kwargs["data"]], columns="all", rtype="list")
                result = libsipy.base.anovakruskal(data_values)
                retR = "H = %.3f; p-value = %s" % (result.statistic, result.pvalue)
        elif operand[0].lower() in ["rm", "repeated-measure"]:
            if data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    anova rm {dataframe|df|frame|table} wide <variable name>

                    Example:
                    let X1 be list 1,2,3,4,5,6
                    let X2 be list 2,3,4,5,6,7
                    let z be dataframe X1:X1 X2:X2
                    anova rm dataframe wide z
                    """
                    data_values = self.data[operand[3]]
                else:
                    """
                    anova rm {dataframe|df|frame|table} wide data=<variable name>

                    Example:
                    let X1 be list 1,2,3,4,5,6
                    let X2 be list 2,3,4,5,6,7
                    let z be dataframe X1:X1 X2:X2
                    anova rm dataframe wide data=z
                    """
                    data_values = self.data[kwargs["data"]]
                retR = libsipy.base.anovaRM_wide(data_values, subject=kwargs.get("subject"))
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR
     
    def do_compute_effsize(self, operand, kwargs):
        """!
        Calculates effect size between 2 sets of observations.

        Commands:
            compute_effsize none {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize none {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize none {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize none {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

            compute_effsize cohen {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize cohen {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize cohen {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize cohen {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

            compute_effsize hedges {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize hedges {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize hedges {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize hedges {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            compute_effsize r {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize r {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize r {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize r {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            compute_effsize pointbiserialr {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize pointbiserialr {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize pointbiserialr {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize pointbiserialr {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            compute_effsize eta-square {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize eta-square {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize eta-square {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize eta-square {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            compute_effsize odds-ratio {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize odds-ratio {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize odds-ratio {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize odds-ratio {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            compute_effsize AUC {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize AUC {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize AUC {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize AUC {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            compute_effsize CLES {list|series|tuple|vector} <variable name A> <variable name B>
            compute_effsize CLES {list|series|tuple|vector} data=<variable name A>,<variable name B>
            compute_effsize CLES {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            compute_effsize CLES {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

        Notes:
            none returns no effect size. r is the independent-groups
            correlation effect size, not Pearson correlation between paired
            observations. AUC and CLES are empirical pairwise probabilities.
            odds-ratio requires both samples to be binary and coded 0/1.

        @return: String containing results of command execution
        """
        data_type = operand[1].lower()
        if operand[0].lower() in ["none"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize none {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize none list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize none {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize none list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_none(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize none {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize none dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize none {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize none dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_none(data_valuesA, data_valuesB)
        elif operand[0].lower() in ["cohen", "d"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize cohen {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize cohen list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize cohen {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize cohen list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_cohen(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize cohen {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize cohen dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize cohen {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize cohen dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_cohen(data_valuesA, data_valuesB)  
        elif operand[0].lower() in ["hedges", "g"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize hedges {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize hedges list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize hedges {list|series|tuple|vector} data=<variable name A>,<variable name B>
                    
                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize hedges list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_hedges(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize hedges {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize hedges dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize hedges {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize hedges dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_hedges(data_valuesA, data_valuesB)              
        elif operand[0].lower() in ["pearson", "r"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize r {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize r list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize r {list|series|tuple|vector} data=<variable name A>,<variable name B>
                    
                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize r list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_r(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize r {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize r dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize r {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize r dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_r(data_valuesA, data_valuesB)  
        elif operand[0].lower() in ["pointbiserialr"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_pointbiserialr(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_pointbiserialr(data_valuesA, data_valuesB)
        elif operand[0].lower() in ["eta-square"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize eta-square {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize eta-square list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize eta-square {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize eta-square list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_etasquare(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize eta-square {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize eta-square dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize eta-square {dataframe|df|frame|table} data=wide <variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize eta-square dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_etasquare(data_valuesA, data_valuesB)              
        elif operand[0].lower() in ["odds-ratio", "or"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize odds-ratio {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize odds-ratio list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize odds-ratio {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize odds-ratio list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_oddsratio(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize odds-ratio {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize odds-ratio dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize odds-ratio {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize odds-ratio dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_oddsratio(data_valuesA, data_valuesB)              
        elif operand[0].lower() in ["AUC", "auc"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize AUC {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize auc list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize AUC {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize auc list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_AUC(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize AUC {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>"

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize auc dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize AUC {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize auc dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_AUC(data_valuesA, data_valuesB)              
        elif operand[0].lower() in ["CLES", "cles"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    compute_effsize CLES {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize cles list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    compute_effsize CLES {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    compute_effsize cles list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.compute_effsize_CLES(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    compute_effsize CLES {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize cles dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    compute_effsize CLES {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    compute_effsize cles dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.compute_effsize_CLES(data_valuesA, data_valuesB)                                 
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_correlate(self, operand, kwargs):
        """!
        Performs correlation on values.

        Commands:
            correlate pearson {list|series|tuple|vector} <variable name A> <variable name B>
            correlate pearson {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            
            correlate spearman {list|series|tuple|vector} <variable name A> <variable name B>
            correlate spearman {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            
            correlate kendall {list|series|tuple|vector} <variable name A> <variable name B>
            correlate kendall {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            
            ####### not working ##### correlate bicor {list|series|tuple|vector} <variable name A> <variable name B>
            
            correlate bicor {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            
            correlate percbend {list|series|tuple|vector} <variable name A> <variable name B>
            correlate percbend {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
           
            ####### warning ####### correlate skipped {list|series|tuple|vector} <variable name A> <variable name B>
            ####### warning ####### correlate skipped {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            
            ##### shepherd not working #####

            correlate kendall {list|series|tuple|vector} <variable name A> <variable name B>
            correlate kendall {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            
            correlate distance {list|series|tuple|vector} <variable name A> <variable name B> [seed=<int>] [n_boot=<int>] [alternative=greater|less|two-sided]
            correlate distance {dataframe|df|frame|table} wide <variable name> <series name A> <series name B> [seed=<int>] [n_boot=<int>] [alternative=greater|less|two-sided]
             
            ##### not working correlate cv1 {list|series|tuple|vector} <variable name A> <variable name B>
            correlate cv1 {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            
            correlate cv2 {list|series|tuple|vector} <variable name A> <variable name B>
            correlate cv2 {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>####

        @return: String containing results of command execution
        """
        data_type = operand[1].lower()
        if operand[0].lower() in ["pearson", "r"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    correlate pearson {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate pearson list x y"""
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    correlate pearson {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate pearson list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.correlatePearson(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._correlation_envelope("correlatePearson", retR))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    correlate pearson {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate pearson dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    correlate pearson {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate pearson dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.correlatePearson(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._correlation_envelope("correlatePearson", retR))
        elif operand[0].lower() in ["spearman"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    correlate spearman {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate spearman list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    correlate spearman {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate spearman list x y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.correlateSpearman(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._correlation_envelope("correlateSpearman", retR))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    correlate spearman {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate spearman dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    correlate spearman {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example: 
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate spearman dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.correlateSpearman(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._correlation_envelope("correlateSpearman", retR))
        elif operand[0].lower() in ["kendall"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    correlate kendall {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate kendall list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    correlate kendall {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate kendall list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.correlateKendall(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._correlation_envelope("correlateKendall", retR))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    correlate kendall {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate kendall dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    correlate kendall {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate kendall dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.correlateKendall(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._correlation_envelope("correlateKendall", retR))
        elif operand[0].lower() in ["bicor"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    correlate bicor {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate bicor list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    correlate bicor {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate bicor list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.correlateBicor(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    correlate bicor {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate bicor dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    correlate bicor {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate bicor dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.correlateBicor(data_valuesA, data_valuesB)
        elif operand[0].lower() in ["percbend"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    correlate percbend {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate percbend list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    correlate percbend {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate percbend list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.correlatePercbend(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    correlate percbend {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate percbend dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    correlate percbend {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate percbend dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.correlatePercbend(data_valuesA, data_valuesB)
        elif operand[0].lower() in ["skipped"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    correlate skipped {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate skipped list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    correlate skipped {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate skipped list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.correlateSkipped(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    correlate skipped {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate skipped dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    correlate skipped {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate skipped dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.correlateSkipped(data_valuesA, data_valuesB)
        # elif operand[0].lower() in ["shepherd"]:
        #     if data_type in ["list", "series", "tuple", "vector"]:
        #         # correlate skipped {list|series|tuple|vector} <variable name A> <variable name B>
        #         data_valuesA = self.data[operand[2]]
        #         data_valuesB = self.data[operand[3]]
        #         retR = libsipy.base.correlateShepherd(data_valuesA, data_valuesB)
        #     elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
        #         # correlate skipped {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
        #         data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
        #         data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
        #         retR = libsipy.base.correlateShepherd(data_valuesA, data_valuesB)
        elif operand[0].lower() in ["distance"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    correlate distance {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate distance list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    correlate distance {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    correlate distance list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.correlateDistance(data_valuesA, data_valuesB, alternative=kwargs.get("alternative", "greater").lower(), n_boot=int(kwargs.get("n_boot", 1000)), seed=int(kwargs.get("seed", 42)))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    correlate distance {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate distance dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    correlate distance {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    correlate distance dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.correlateDistance(data_valuesA, data_valuesB, alternative=kwargs.get("alternative", "greater").lower(), n_boot=int(kwargs.get("n_boot", 1000)), seed=int(kwargs.get("seed", 42)))
        # elif operand[0].lower() in ["2cv"]:
        #     if data_type in ["list", "series", "tuple", "vector"]:
        #         # correlate skipped {list|series|tuple|vector} <variable name A> <variable name B>
        #         if "data" not in kwargs:
        #             # correlate pearson {list|series|tuple|vector} <variable name A> <variable name B>
        #             data_valuesA = self.data[operand[2]]
        #             data_valuesB = self.data[operand[3]]
        #         else:
        #             datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
        #             data_valuesA = self.data[datavar[0]]
        #             data_valuesB = self.data[datavar[1]]
        #         retR = libsipy.base.correlate2cv(data_valuesA, data_valuesB)
        #     elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
        #         # correlate skipped {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
        #         if "data" not in kwargs:
        #             # correlate pearson {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
        #             data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
        #             data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
        #         else:
        #             datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
        #             dA = [x.strip() for x in datavar[0].split(".")]
        #             dB = [x.strip() for x in datavar[1].split(".")]
        #             data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
        #             data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
        #         retR = libsipy.base.correlate2cv(data_valuesA, data_valuesB)
        # elif operand[0].lower() in ["1cv"]:
        #     if data_type in ["list", "series", "tuple", "vector"]:
        #         # correlate skipped {list|series|tuple|vector} <variable name A> <variable name B>
        #         if "data" not in kwargs:
        #             # correlate pearson {list|series|tuple|vector} <variable name A> <variable name B>
        #             data_valuesA = self.data[operand[2]]
        #             data_valuesB = self.data[operand[3]]
        #         else:
        #             datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
        #             data_valuesA = self.data[datavar[0]]
        #             data_valuesB = self.data[datavar[1]]
        #         retR = libsipy.base.correlate1cv(data_valuesA, data_valuesB)
        #     elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
        #         # correlate skipped {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
        #         if "data" not in kwargs:
        #             # correlate pearson {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
        #             data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
        #             data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
        #         else:
        #             datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
        #             dA = [x.strip() for x in datavar[0].split(".")]
        #             dB = [x.strip() for x in datavar[1].split(".")]
        #             data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
        #             data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
        #         retR = libsipy.base.correlate1cv(data_valuesA, data_valuesB)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR.to_string() if hasattr(retR, "to_string") else retR)
        return retR
    
    def do_describe(self, operand, kwargs):
        """!
        Calculating various descriptions (standard deviation, variance, standarad error) of the values.

        Commands: 
            describe {kurtosis|kurt} <variable_name>
            describe {skew|sk} <variable_name>
            describe {stdev|stdev.s|s|sd} <variable_name>
            describe se <variable_name>
            describe {var|var.s} <variable_name>

            describe {kurtosis|kurt} data=<variable_name>
            describe {skew|sk} data=<variable_name>
            describe {stdev|stdev.s|s|sd} data=<variable_name>
            describe se data=<variable_name>
            describe {var|var.s} data=<variable_name>

        Notes:
            Variance and standard deviation are sample statistics.
            Skewness and Fisher excess kurtosis use biased population-moment
            definitions, not adjusted sample definitions.

        @return: String containing results of command execution
        """
        if "data" in kwargs:
            data_values = self.data[kwargs["data"]]
        else:
            variable_name = operand[1]
            data_values = self.data[variable_name]
        if operand[0].lower() in ["kurtosis" , "kurt"]:
            """
            describe {kurtosis|kurt} <variable name>
            describe {kurtosis|kurt} data=<variable name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            describe kurtosis x
            describe kurtosis data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.kurtosis_structured(data_values))
            retR = "Kurtosis = %s" % self._legacy_value(envelope["summary"]["value"])
        elif operand[0].lower() in ["skew" , "sk"]:
            """
            describe {skew|sk} <variable_name>
            describe {skew|sk} data=<variable_name>

            Example: 
            let x be list 2,3,4,5,6,7,8,9
            describe skew x
            describe skew data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.skew_structured(data_values))
            retR = "Skew = %s" % self._legacy_value(envelope["summary"]["value"])
        elif operand[0].lower() in ["stdev", "stdev.s", "s", "sd"]:
            """
            describe {stdev|stdev.s|s|sd} <variable_name>
            describe {stdev|stdev.s|s|sd} data=<variable_name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            describe stdev x
            describe stdev data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.standardDeviation_structured(data_values))
            retR = "Standard deviation = %s" % self._legacy_value(envelope["summary"]["value"])
        elif operand[0].lower() in ["se"]:
            """
            describe se <variable_name>
            describe se data=<variable_name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            describe se x
            describe se data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.standardError_structured(data_values))
            retR = "Standard error = %s" % self._legacy_value(envelope["summary"]["value"])
        elif operand[0].lower() in ["var", "var.s"]:
            """
            describe {var|var.s} <variable_name>
            describe {var|var.s} data=<variable_name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            describe var x
            describe var data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.variance_structured(data_values))
            retR = "Variance = %s" % self._legacy_value(envelope["summary"]["value"])
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_environment(self, operand, kwargs):
        """!
        Functions to manage SiPy environment.

        Commands: 
            environment combine
            environment execlog path=<file path of saved environment> format=<format>
            environment load path=<file path of saved environment> format=<format>
            environment save name=<name to save to> format=<format to save as>

        @return: String containing results of command execution
        """
        
        if operand[0].lower() == "combine":
            """
            environment combine
            """
            env = {"count": self.count, "environment": self.environment, "history": self.history, "data": self.data, "result": self.result, "timestamp": self.timestamp}
            retR = "Environmental variables = %s" % env
        elif operand[0].lower() == "del-all":
            """
            environment del-all

            Example:
            let x be list 2,3,4,5,6,7,8,9
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            show history
            show data
            show result
            environment del-all
            show history
            show data
            show result
            """
            self.count = 0
            self.history = {}
            self.data = {}
            self.structured_result = {}
            self.result = {}
            retR = "Environment cleared"
        elif operand[0].lower() == "del-data":
            """
            environment del-data <data name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            show data
            environment del-data x
            show data
            """
            try:
                del self.data[operand[1]]
                retR = "Data %s deleted" % operand[1]
            except KeyError:
                retR = "Data %s not found" % operand[1]
        elif operand[0].lower() == "del-item":
            """
            environment del-item <history number>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            show result
            show history
            show item 2
            environment del-item 2
            show result
            show history
            show item 2
            """
            try:
                item = str(int(operand[1]))
                del self.history[item]
                del self.result[item]
                retR = "History and result for Item %s is deleted" % item
            except KeyError:
                retR = "Item %s not found" % item
        elif operand[0].lower() == "load":
            """
            environment load path=<file path of saved environment> format=<format>

            Example:
            environment load path=wspace.SEnvJ format=json
            """
            fmat = str(kwargs.get("format", "ini")).lower()
            if fmat not in ("ini", "json"):
                retR = "Unsupported workspace format '%s'. Supported formats are 'ini' and 'json'." % fmat
            elif not kwargs.get("path"):
                retR = "Workspace load requires a non-empty path."
            else:
                filepath = os.path.abspath(kwargs["path"])
                try:
                    if fmat == "ini":
                        env = libsipy.workspace.load_workspace_ini(filepath)
                    else:
                        env = libsipy.workspace.load_workspace_json(filepath)

                    required = ("count", "environment", "history", "data", "result", "timestamp")
                    missing = [key for key in required if key not in env]
                    if missing:
                        raise ValueError("Workspace is missing required fields: %s" % ", ".join(missing))
                    if isinstance(env["count"], bool) or not isinstance(env["count"], int):
                        raise ValueError("Workspace count must be an integer")
                    for key in required[1:]:
                        if not isinstance(env[key], dict):
                            raise ValueError("Workspace field '%s' must be a dictionary" % key)
                except (OSError, ValueError, TypeError, KeyError) as exc:
                    retR = "Unable to load workspace from %s: %s" % (filepath, exc)
                else:
                    (
                        self.count,
                        self.environment,
                        self.history,
                        self.data,
                        self.result,
                        self.timestamp,
                    ) = (env[key] for key in required)
                    retR = "Environment loaded from %s. Format = %s" % (filepath, fmat)
        elif operand[0].lower() == "save":
            """
            environment save name=<name to save to> format=<format to save as>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            mean geometric x
            normality kurtosis data=z
            environment save name=wspace format=json
            """
            active_command_id = getattr(self, "_active_command_id", None)
            saved_count = int(active_command_id) if active_command_id is not None else self.count
            env = {"count": saved_count, "environment": self.environment, "history": self.history, "data": self.data, "result": self.result, "timestamp": self.timestamp}
            name = kwargs.get("name", "workspace")
            fmat = str(kwargs.get("format", "ini")).lower()
            if fmat not in ("ini", "json"):
                retR = "Unsupported workspace format '%s'. Supported formats are 'ini' and 'json'." % fmat
            else:
                extension = ".SEnvI" if fmat == "ini" else ".SEnvJ"
                filename = os.path.abspath(name + extension)
                if fmat == "ini":
                    libsipy.workspace.save_workspace_ini(filename, env)
                else:
                    libsipy.workspace.save_workspace_json(filename, env)
                retR = "Environment saved as %s. Format = %s" % (filename, fmat)
        elif operand[0].lower() == "execlog":
            """
            environment execlog name=<name to save to> format=<format to save as>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            mean geometric x
            normality kurtosis data=z
            environment execlog name=execution_log format=ini
            environment execlog name=execution_log format=json
            """
            log_timestamp = {"UTC_epoch": time.time(), "Local_Time": str(datetime.datetime.now())}
            env = {
                "sipy_version": sipy_info.release_number, 
                "sipy_codename": sipy_info.release_code_name, 
                "sipy_release_date": sipy_info.release_date,
                "environment": self.environment, 
                "log_generation_timestamp": log_timestamp, 
                "history": self.history, 
                "result": self.result, 
                "timestamp": self.timestamp, 
                "system_information": libsipy.execution_log.get_system_information(self.environment), 
                "important_python_packages": libsipy.execution_log.get_package_information()
                }
            if "name" in kwargs: name = kwargs["name"]
            else: name = "execution_log"
            if "format" in kwargs: fmat = kwargs["format"]
            else: fmat = "ini"
            if fmat == "ini":
                filename = name + ".SLogI"
                filename = os.path.abspath(filename)
                result = libsipy.execution_log.save_execution_log_ini(filename, env)
            elif fmat == "json":
                filename = name + ".SLogJ"
                filename = os.path.abspath(filename)
                result = libsipy.execution_log.save_execution_log_json(filename, env)
            retR = "Execution log saved as %s. Format = %s" % (filename, fmat)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_execute(self, operand, kwargs):
        """!
        Performs external script execution.

        Commands: 
            execute r <script path> {keyword parameters to the script file}
            execute julia <script path> {keyword parameters to the script file}
            execute python <script path> {keyword parameters to the script file}
            execute shell command=<command to execute>
            .<command to execute>

        @return: String containing results of command execution
        """
        if operand[0].lower() != "shell":
            script_path = os.path.abspath(operand[1])
        if operand[0].lower() in ["r"]:
            """
            execute r <script path> {keyword parameters to the script file}

            Example: 
            execute r example_scripts\\r_lm.R inputfile=example_scripts\\lm_data.csv formula="yN ~ x1 + x2 + x3 + x4 + x5"
            """
            retR = libsipy.r_wrap.execute(script_path, kwargs, self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["julia", "jl"]:
            """
            execute julia <script path> {keyword parameters to the script file}

            Example: 
            execute julia example_scripts\\julia_lm.jl inputfile=example_scripts\\lm_data.csv response=yN predictors="x1,x2,x3,x4,x5"
            """
            retR = libsipy.julia_wrap.execute(script_path, kwargs, self.environment["julia_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["python", "py"]:
            """
            execute python <script path> {keyword parameters to the script file}

            Example: 
            execute python example_scripts\\python_lm.py inputfile=example_scripts\\lm_data.csv response=yN predictors="x1,x2,x3,x4,x5"
            """
            retR = libsipy.utils.execute_python(script_path, kwargs, self.environment["python_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["command", "cmd", "shell", "sh"]:
            """
            execute shell command=<command to execute>
            .<command to execute>

            Example: 
            execute shell command="dir /p | findstr "sipy*""
            .dir /p | findstr "sipy*"
            """
            command = kwargs["command"]
            if command.startswith('"') and command.endswith('"'):
                command = command[1:-1]
            retR = libsipy.utils.execute_shell(command)
            retR = "\n".join(retR)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_Julia_regression(self, operand, kwargs):
        """!
        Performs Julia-based regression(s).

        Commands: 
            jregress lasso data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            jregress {lm|linear|lin} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

        @return: String containing results of command execution
        """
        df = self.data[kwargs["data"]]
        dependent_variable = kwargs["y"]
        if ("x" not in kwargs) or (kwargs["x"].lower() in ["none", "all"]):
             independent_variables = None
        else:
            independent_variables = [x.strip() for x in kwargs["x"].split(self.environment["separator"])]
        if operand[0].lower() in ["lasso"]:
            """
            jregress lasso data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            jregress lasso data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.julia_wrap.regression_structured(df, dependent_variable, independent_variables, "lasso", self.environment["julia_exe"]))
        elif operand[0].lower() in ["lm", "linear", "lin"]:
            """
            jregress {lm|linear|lin} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            jregress lm data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.julia_wrap.regression_structured(df, dependent_variable, independent_variables, "lm", self.environment["julia_exe"]))
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR
    
    def do_let(self, operand, kwargs):
        """!
        Assign a value or list of values to a variable.

        Commands: 
            let <variable_name> be {numeric|number|num|integer|int|float|value} <value>
            let <variable_name> be {list|series|tuple|vector} <comma-separated values>
            let <variable_name> be {dataframe|df|frame|table} <data descriptor>
            let <variable_name> csv <file name>
            let <new_variable_name> from {dataframe|df|frame|table} <existing_variable_name> <series name>
            let <new_variable_name> melt <existing_variable_name> factor_name=<name of new factor> value_name=<name of value>
            let <new_variable_name> merge <existing_variable_name A> <existing_variable_name B> on=<column(s) to merge on, comma-separated> how=<type of merge>
            let <new_variable_name> pivot <existing_variable_name> columns=<column(s) to pivot, comma-separated> values=<value column(s), comma-separated>

        @return: String containing results of command execution
        """
        variable_name = operand[0]
        if operand[1].lower() == "be":
            data_type = operand[2]
            if data_type.lower() in ["numeric", "number", "num", "integer", "int", "float", "value"]:
                # let <variable_name> be {numeric|number|num|integer|int|float|value} <value>
                data_values = operand[3]
                self.data[variable_name] = float(data_values)
                retR = "%s = %s" % (variable_name, str(data_values))
            elif data_type.lower() in ["list", "clist", "series", "tuple", "vector"]:
                # let <variable_name> be {list|clist|series|tuple|vector} <comma-separated values>
                data_values = "".join(operand[3:])
                data_values = [float(x) for x in data_values.split(self.environment["separator"])]
                self.data[variable_name] = pd.Series(data_values)
                retR = "%s = %s" % (variable_name, str(data_values))
            elif data_type.lower() in ["dlist"]:
                # let <variable_name> be dlist <comma-separated values>
                data_values = "".join(operand[3:])
                data_values = [int(x) for x in data_values.split(self.environment["separator"])]
                self.data[variable_name] = pd.Series(data_values)
                retR = "%s = %s" % (variable_name, str(data_values))
            elif data_type.lower() in ["slist"]:
                # let <variable_name> be slist <comma-separated values>
                data_values = "".join(operand[3:])
                data_values = [str(x) for x in data_values.split(self.environment["separator"])]
                self.data[variable_name] = pd.Series(data_values)
                retR = "%s = %s" % (variable_name, str(data_values))
            elif data_type.lower() in ["dataframe", "df", "frame", "table"]:
                # let <variable_name> be {dataframe|df|frame|table} <data descriptor>
                data_values = operand[3:]
                source_descriptors = [x.split(":") for x in data_values]
                source_data = {}
                for d in source_descriptors: 
                    source_data[d[0]] = self.data[d[1]]
                self.data[variable_name] = pd.concat(source_data, axis=1)
                retR = "%s = %s" % (variable_name, str(data_values))
        elif operand[1].lower() == "csv":
                csv_path = os.path.abspath(operand[2])
                self.data[variable_name].to_csv(csv_path, index=False)
                retR = "%s saved as %s" % (variable_name, csv_path)
        elif operand[1].lower() == "from" and operand[2].lower() in ["dataframe", "df", "frame", "table"]:
            if len(operand) == 5:
                # let <new_variable_name> from {dataframe|df|frame|table} <existing_variable_name> <series name>
                data_values = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                self.data[variable_name] = data_values
                retR = "%s from %s.%s; %s = %s" % (variable_name, operand[3], operand[4], variable_name, str(data_values))
        elif operand[1].lower() == "melt":
            # let <new_variable_name> melt <existing_variable_name> factor_name=<name of new factor> value_name=<name of value>
            if "retained_factors" in kwargs:
                id_vars = [str(f.strip()) for f in kwargs["retained_factors"].split(self.environment["separator"])]
                id_vars = ["ID"]
            else:
                id_vars = []
            data_values = libsipy.data_wrangler.df_melt(df=self.data[operand[2]], id_vars=id_vars, var_name=kwargs["factor_name"], value_name=kwargs["value_name"])
            self.data[variable_name] = data_values
            retR = "%s melted into %s" % (operand[2], variable_name)
        elif operand[1].lower() == "merge":
            # let <new_variable_name> merge <existing_variable_name A> <existing_variable_name B> on=<column(s) to merge on, comma-separated> how=<type of merge>
            if "how" in kwargs: how = kwargs["how"].lower()
            else: how = "inner"
            if "on" in kwargs:
                on = [str(f.strip()) for f in kwargs["on"].split(self.environment["separator"])]
                if len(on) == 1: on = on[0]
            else:
                on = None
            data_values = libsipy.data_wrangler.df_merge(dfA=self.data[operand[2]], dfB=self.data[operand[3]], on=on, how=how)
            self.data[variable_name] = data_values
            retR = "%s and %s merged into %s" % (operand[2], operand[3], variable_name)
        elif operand[1].lower() == "pivot":
            # let <new_variable_name> pivot <existing_variable_name> columns=<column(s) to pivot, comma-separated> values=<value column(s), comma-separated>
            columns = "|".join([x for x in kwargs["columns"].split(self.environment["separator"])])
            values = "|".join([x for x in kwargs["values"].split(self.environment["separator"])])
            data_values = libsipy.data_wrangler.df_pivot(df=self.data[operand[2]], columns=columns, values= values)
            self.data[variable_name] = data_values
            retR = "%s pivoted into %s" % (operand[2], variable_name)
        print(retR)
        return retR

    def do_log(self, operand, kwargs):
        """!
        Operations pertaining to execution logs.

        Commands:
            log compare_system name=<name of log file>
            log compare_result name=<name of log file>
            log extract_history name=<name of log file>
            log read name=<name of log file>
            log save name=<name to save to> format=<format to save as>

        @return: String containing results of command execution
        """
        if operand[0] == "compare_system":
            """
            log compare_system name=<name of log file>

            Example:
            log compare_system name=execution_log.SLogI
            log compare_system name=execution_log.SLogJ
            """
            filepath = os.path.abspath(kwargs["name"])
            retR = libsipy.execution_log.compare_system(filepath)
        elif operand[0] == "compare_result":
            """
            log compare_result name=<name of log file>

            Example:
            log compare_result name=execution_log.SLogI
            log compare_result name=execution_log.SLogJ
            """
            filepath = os.path.abspath(kwargs["name"])
            # extract_history returns list of {index, command, result, timestamp}
            entries = libsipy.execution_log.extract_history(filepath)
            comparisons = []
            for e in entries:
                cmd = e.get("command")
                logged_res = e.get("result")
                ts = e.get("timestamp")
                comparisons.append(f"Command: {cmd}")
                comparisons.append(f"Logged timestamp: {ts}")
                comparisons.append(f"Logged result: {logged_res}")
                # Rerun the command using the interpreter; capture returned value
                try:
                    new_res = self.interpret(cmd)
                except Exception as exc:
                    new_res = f"__EXCEPTION__ {exc}"
                comparisons.append(f"New result: {new_res}")
                status = "Match" if str(new_res) == str(logged_res) else "Mismatch"
                comparisons.append(f"Status: {status}")
                comparisons.append("")
            retR = "\n".join(comparisons)
        elif operand[0] == "extract_history":
            """
            log extract_history name=<name of log file>

            Example:
            log extract_history name=execution_log.SLogI
            log extract_history name=execution_log.SLogJ
            """
            filepath = os.path.abspath(kwargs["name"])
            retR = libsipy.execution_log.extract_history(filepath)
        elif operand[0] == "read":
            """
            log read name=<name of log file>

            Example:
            log read name=execution_log.SLogI
            log read name=execution_log.SLogJ
            """
            filepath = os.path.abspath(kwargs["name"])
            if kwargs["name"].endswith(".SLogI"):
                retR = libsipy.execution_log.load_execution_log_ini(filepath)
            elif kwargs["name"].endswith(".SLogJ"):
                retR = libsipy.execution_log.load_execution_log_json(filepath)
        elif operand[0] == "save":
            """
            log save name=<name to save to> format=<format to save as>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            mean geometric x
            normality kurtosis data=z
            log save name=execution_log format=ini
            log save name=execution_log format=json
            """
            retR = self.do_environment(['execlog'], kwargs)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        if operand[0].lower() not in ["save"]: print(retR)
        return retR

    def _store_structured(self, envelope):
        """Store envelope under active command ID (transient only)."""
        command_id = getattr(self, "_active_command_id", None)
        if command_id is not None:
            if not hasattr(self, "structured_result"):
                self.structured_result = {}
            self.structured_result[command_id] = envelope
        return envelope

    @staticmethod
    def _legacy_value(value):
        # Envelope converts non-finite to None; legacy display showed
        # the original float. NaN is the degenerate case produced by
        # these handlers; preserve its legacy spelling.
        return "nan" if value is None else value


    def _structured_lines(self, envelope):
        """Store envelope; return legacy joined-stdout string.

        Error/partial envelopes raise so interpret() preserves its
        CommandExecutionError behaviour, as legacy wrappers raised.
        """
        self._store_structured(envelope)
        if envelope.get("status") != "ok":
            raise RuntimeError(
                envelope.get("error") or envelope.get("stderr")
                or "structured execution failed")
        return "\n".join(
            (envelope.get("stdout") or "").strip().splitlines())


    def do_mean(self, operand, kwargs):
        """!
        Calculating various means (arithmetic mean, geometric mean, harmonic mean) of the values.

        Commands: 
            mean {arithmetic|amean|average|avg|mean} <variable_name>
            mean {geometric|gmean|geo} <variable_name>
            mean {harmonic|hmean|harm} <variable_name>

            mean {arithmetic|amean|average|avg|mean} data=<variable_name>
            mean {geometric|gmean|geo} data=<variable_name>
            mean {harmonic|hmean|harm} data=<variable_name>

        @return: String containing results of command execution
        """
        if "data" in kwargs:
            data_values = self.data[kwargs["data"]]
        else:
            variable_name = operand[1]
            data_values = self.data[variable_name]
        if operand[0].lower() in ["arithmetic", "amean", "average", "avg", "mean"]:
            """
            mean {arithmetic|amean|average|avg|mean} <variable_name>
            mean {arithmetic|amean|average|avg|mean} data=<variable_name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            mean arithmetic x
            mean arithmetic data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.arithmeticMean_structured(data_values))
            retR = "Arimethic mean = %s" % self._legacy_value(envelope["summary"]["value"])
        elif operand[0].lower() in ["geometric", "gmean", "geo"]:
            """
            mean {geometric|gmean|geo} <variable_name>
            mean {geometric|gmean|geo} data=<variable_name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            mean geometric x
            mean geometric data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.geometricMean_structured(data_values))
            retR = "Geometric mean = %s" % self._legacy_value(envelope["summary"]["value"])
        elif operand[0].lower() in ["harmonic", "hmean", "harm"]:
            """
            mean {harmonic|hmean|harm} <variable_name>
            mean {harmonic|hmean|harm} data=<variable_name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            mean harmonic x
            mean harmonic data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.harmonicMean_structured(data_values))
            retR = "Harmonic mean = %s" % self._legacy_value(envelope["summary"]["value"])
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_normality(self, operand, kwargs):
        """!
        Perform normality test(s) on the values.

        Commands: 
            normality kurtosis <variable_name>
            normality {jarquebera|jb} <variable_name>
            normality {shapirowilk|sw} <variable_name>
            normality {skewtest|sk} <variable_name>

            normality kurtosis data=<variable_name>
            normality {jarquebera|jb} data=<variable_name>
            normality {shapirowilk|sw} data=<variable_name>
            normality {skewtest|sk} data=<variable_name>

        @return: String containing results of command execution
        """
        if "data" in kwargs:
            data_values = self.data[kwargs["data"]]
        else:
            variable_name = operand[1]
            data_values = self.data[variable_name]
        if operand[0].lower() == "kurtosis":
            """
            normality kurtosis <variable_name>
            normality kurtosis data=<variable_name>

            Example (list):
            let x be list 2,3,4,5,6,7,8,9
            normality kurtosis x
            normality kurtosis data=x

            Example (dataframe):
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            normality kurtosis z
            normality kurtosis data=z
            """
            envelope = self._store_structured(libsipy.python_adapters.kurtosisNormalityTest_structured(data_values))
            retR = "Z-score = %s; p-value = %s" % (str(self._legacy_value(envelope["summary"]["statistic"])), str(self._legacy_value(envelope["summary"]["p_value"])))
        elif operand[0].lower() in ["jb" , "jarquebera" , "jarqueBera"]:
            """
            normality {jarquebera|jb} <variable_name>
            normality {jarquebera|jb} data=<variable_name>

            Example (list):
            let x be list 2,3,4,5,6,7,8,9
            normality jarquebera x
            normality jarquebera data=x

            Example (dataframe):
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            normality jarquebera z
            normality jarquebera data=z
            """
            envelope = self._store_structured(libsipy.python_adapters.jarqueBeraNormalityTest_structured(data_values))
            retR = "Statistic = %s; p-value = %s" % (str(self._legacy_value(envelope["summary"]["statistic"])), str(self._legacy_value(envelope["summary"]["p_value"])))
        elif operand[0].lower() in ["shapirowilk" , "sw" , "shapiroWilk"]:
            """
            normality {shapirowilk|sw} <variable_name>
            normality {shapirowilk|sw} data=<variable_name>

            Example (list):
            let x be list 2,3,4,5,6,7,8,9
            normality shapirowilk x
            normality shapirowilk data=x

            Example (dataframe):
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            normality shapirowilk z
            normality shapirowilk data=z
            """
            envelope = self._store_structured(libsipy.python_adapters.shapiroWilkNormalityTest_structured(data_values))
            retR = "Statistic = %s; p-value = %s" % (str(self._legacy_value(envelope["summary"]["statistic"])), str(self._legacy_value(envelope["summary"]["p_value"])))
        elif operand[0].lower() in ["skewtest" , "sk"]:
            """
            normality {skewtest|sk} <variable_name>
            normality {skewtest|sk} data=<variable_name>

            Example (list):
            let x be list 2,3,4,5,6,7,8,9
            normality skewtest x
            normality skewtest data=x

            Example (dataframe):
            let X1 be list 1,2,3,4,5,6
            let X2 be list 2,3,4,5,6,7
            let X3 be list 3,4,5,6,7,8
            let z be dataframe X1:X1 X2:X2 X3:X3
            normality skewtest z
            normality skewtest data=z
            """
            envelope = self._store_structured(libsipy.python_adapters.skewNormalityTest_structured(data_values))
            retR = "Z-score = %s; p-value = %s" % (str(self._legacy_value(envelope["summary"]["statistic"])), str(self._legacy_value(envelope["summary"]["p_value"])))
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_plot(self, operand, kwargs):
        """!
        Creates plots using seaborn plotting functions.

        Commands: 
            plot histplot {list|series|tuple|vector} <variable name>
            plot histplot {list|series|tuple|vector} data=<variable name>
            plot histplot {list|series|tuple|vector} data=<variable name> bins=<int> kde=<bool> ...
            plot histplot {dataframe|df|frame|table} data=<variable name>.<column name> bins=<int> kde=<bool> ...
            
            plot boxplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name>
            plot boxplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name>
            plot boxplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name> hue=<column name> palette=<palette name> ...
            
            plot scatterplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name>
            plot scatterplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name>
            plot scatterplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name> hue=<column name> size=<column name> palette=<palette name> ...
            
            plot regplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name>
            plot regplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name>
            plot regplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name> order=<int> scatter=<bool> color=<color> ...

        @return: String containing results of command execution
        """
        plot_type = operand[0].lower() if len(operand) > 0 else None
        if plot_type in ["histplot", "histogram", "hist"]:
            data_type = operand[1].lower() if len(operand) > 1 else None
            
            # Handle list/series/tuple/vector data types
            if data_type in ["list", "series", "tuple", "vector"]:
                # Handle positional syntax: plot histplot list variable_name
                if "data" not in kwargs:
                    """
                    plot histplot {list|series|tuple|vector} <variable name>
                    
                    Example:
                    let x be list 1,2,3,4,5,6,7,8,9
                    plot histplot list x
                    """
                    if len(operand) < 3:
                        retR = "Error: Variable name required for histplot"
                    else:
                        data_values = self.data[operand[2]]
                        libsipy.plot.seaborn_histogram(data_values)
                        retR = "Histogram plotted successfully for variable: %s" % operand[2]
                # Handle keyword syntax: plot histplot list data=variable_name [kwargs]
                else:
                    """
                    plot histplot {list|series|tuple|vector} data=<variable name>
                    plot histplot {list|series|tuple|vector} data=<variable name> bins=20 kde=true
                    
                    Example:
                    let x be list 1,2,3,4,5,6,7,8,9
                    plot histplot list data=x
                    plot histplot list data=x bins=20 kde=true
                    """
                    data_values = self.data[kwargs["data"]]
                    
                    # Extract and prepare plotting kwargs (excluding 'data' key)
                    plot_kwargs = {k: v for k, v in kwargs.items() if k != "data"}
                    
                    # Convert string boolean values to actual booleans (e.g., "true" -> True)
                    # Convert string integers to actual integers (e.g., "20" -> 20 for bins parameter)
                    for key in plot_kwargs:
                        if isinstance(plot_kwargs[key], str) and plot_kwargs[key].lower() in ["true", "false"]:
                            plot_kwargs[key] = plot_kwargs[key].lower() == "true"
                        # Try to convert to int if it looks like a number
                        elif key in ["bins"]:
                            try:
                                plot_kwargs[key] = int(plot_kwargs[key])
                            except ValueError:
                                pass
                    
                    libsipy.plot.seaborn_histogram(data_values, **plot_kwargs)
                    retR = "Histogram plotted successfully for variable: %s" % kwargs["data"]
            
            # Handle dataframe/df/frame/table data types
            elif data_type in ["dataframe", "df", "frame", "table"] and len(operand) == 2:
                """
                plot histplot {dataframe|df|frame|table} data=<variable name>.<column name>
                plot histplot {dataframe|df|frame|table} data=<variable name>.<column name> bins=20 kde=true
                
                Example:
                let x be list 1,2,3,4,5
                let y be list 2,3,4,5,6
                let df be dataframe x:x y:y
                plot histplot dataframe data=df.x
                plot histplot dataframe data=df.y bins=10 kde=true
                """
                if "data" not in kwargs:
                    retR = "Error: Expected format data=dataframe_name.column_name"
                    print(retR)
                    return retR
                # Parse the dataframe.column format
                d = [x.strip() for x in kwargs["data"].split(".")]
                if len(d) != 2:
                    retR = "Error: Expected format data=dataframe_name.column_name"
                else:
                    df_name = d[0]
                    column_name = d[1]
                    data_values = libsipy.data_wrangler.df_extract(df=self.data[df_name], columns=column_name, rtype="list")
                    
                    # Extract and prepare plotting kwargs (excluding 'data' key)
                    plot_kwargs = {k: v for k, v in kwargs.items() if k != "data"}
                    
                    # Convert string boolean values to actual booleans
                    for key in plot_kwargs:
                        if isinstance(plot_kwargs[key], str) and plot_kwargs[key].lower() in ["true", "false"]:
                            plot_kwargs[key] = plot_kwargs[key].lower() == "true"
                        # Try to convert to int if it looks like a number
                        elif key in ["bins"]:
                            try:
                                plot_kwargs[key] = int(plot_kwargs[key])
                            except ValueError:
                                pass
                    
                    libsipy.plot.seaborn_histogram(data_values, **plot_kwargs)
                    retR = "Histogram plotted successfully for column '%s' in dataframe '%s'" % (column_name, df_name)
            else:
                retR = "Error: Unsupported data type '%s' for histplot. Use: list, series, tuple, vector, or dataframe" % data_type
        
        elif plot_type in ["boxplot", "box"]:
            data_type = operand[1].lower() if len(operand) > 1 else None
            
            # Handle dataframe/df/frame/table data types
            if data_type in ["dataframe", "df", "frame", "table"]:
                if "data" not in kwargs:
                    """
                    plot boxplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name>
                    plot boxplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name> hue=<column name>
                    
                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let df be dataframe x:x y:y
                    plot boxplot dataframe df x=x y=y
                    """
                    if len(operand) < 3:
                        retR = "Error: Variable name required for boxplot"
                    else:
                        df_name = operand[2]
                        # Extract kwargs for x and y from operands if provided
                        plot_kwargs = {}
                        if len(operand) > 3:
                            # Handle any positional kwargs (if needed)
                            pass
                        
                        # Check if x and y are in kwargs
                        if "x" not in kwargs or "y" not in kwargs:
                            retR = "Error: Both 'x' and 'y' parameters are required for boxplot"
                        else:
                            plot_kwargs = {k: v for k, v in kwargs.items()}
                            libsipy.plot.seaborn_boxplot(self.data[df_name], **plot_kwargs)
                            retR = "Boxplot plotted successfully for dataframe '%s'" % df_name
                else:
                    """
                    plot boxplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name>
                    plot boxplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name> hue=<column name> palette=Set2
                    
                    Example:
                    let x be list A,A,A,B,B,B
                    let y be list 1,2,3,4,5,6
                    let df be dataframe x:x y:y
                    plot boxplot dataframe data=df x=x y=y
                    """
                    if "x" not in kwargs or "y" not in kwargs:
                        retR = "Error: Both 'x' and 'y' parameters are required for boxplot"
                    else:
                        df_name = kwargs["data"]
                        
                        # Extract and prepare plotting kwargs (keeping all parameters including x and y)
                        plot_kwargs = {k: v for k, v in kwargs.items() if k != "data"}
                        
                        # Convert string boolean values to actual booleans
                        for key in plot_kwargs:
                            if isinstance(plot_kwargs[key], str) and plot_kwargs[key].lower() in ["true", "false"]:
                                plot_kwargs[key] = plot_kwargs[key].lower() == "true"
                        
                        libsipy.plot.seaborn_boxplot(self.data[df_name], **plot_kwargs)
                        retR = "Boxplot plotted successfully for dataframe '%s'" % df_name
            else:
                retR = "Error: Unsupported data type '%s' for boxplot. Use: dataframe, df, frame, or table" % data_type
        
        elif plot_type in ["scatterplot", "scatter"]:
            data_type = operand[1].lower() if len(operand) > 1 else None
            
            # Handle dataframe/df/frame/table data types
            if data_type in ["dataframe", "df", "frame", "table"]:
                if "data" not in kwargs:
                    """
                    plot scatterplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name>
                    plot scatterplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name> hue=<column name>
                    
                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,4,6,8,10
                    let df be dataframe x:x y:y
                    plot scatterplot dataframe df x=x y=y
                    """
                    if len(operand) < 3:
                        retR = "Error: Variable name required for scatterplot"
                    else:
                        df_name = operand[2]
                        # Extract kwargs for x and y from operands if provided
                        plot_kwargs = {}
                        if len(operand) > 3:
                            # Handle any positional kwargs (if needed)
                            pass
                        
                        # Check if x and y are in kwargs
                        if "x" not in kwargs or "y" not in kwargs:
                            retR = "Error: Both 'x' and 'y' parameters are required for scatterplot"
                        else:
                            plot_kwargs = {k: v for k, v in kwargs.items()}
                            libsipy.plot.seaborn_scatterplot(self.data[df_name], **plot_kwargs)
                            retR = "Scatterplot plotted successfully for dataframe '%s'" % df_name
                else:
                    """
                    plot scatterplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name>
                    plot scatterplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name> hue=<column name> size=<column name> palette=Set2
                    
                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,4,6,8,10
                    let df be dataframe x:x y:y
                    plot scatterplot dataframe data=df x=x y=y
                    """
                    if "x" not in kwargs or "y" not in kwargs:
                        retR = "Error: Both 'x' and 'y' parameters are required for scatterplot"
                    else:
                        df_name = kwargs["data"]
                        
                        # Extract and prepare plotting kwargs (keeping all parameters including x and y)
                        plot_kwargs = {k: v for k, v in kwargs.items() if k != "data"}
                        
                        # Convert string boolean values to actual booleans
                        for key in plot_kwargs:
                            if isinstance(plot_kwargs[key], str) and plot_kwargs[key].lower() in ["true", "false"]:
                                plot_kwargs[key] = plot_kwargs[key].lower() == "true"
                        
                        libsipy.plot.seaborn_scatterplot(self.data[df_name], **plot_kwargs)
                        retR = "Scatterplot plotted successfully for dataframe '%s'" % df_name
            else:
                retR = "Error: Unsupported data type '%s' for scatterplot. Use: dataframe, df, frame, or table" % data_type
        
        elif plot_type in ["regplot", "reg", "regressionplot", "regression"]:
            data_type = operand[1].lower() if len(operand) > 1 else None
            
            # Handle dataframe/df/frame/table data types
            if data_type in ["dataframe", "df", "frame", "table"]:
                if "data" not in kwargs:
                    """
                    plot regplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name>
                    plot regplot {dataframe|df|frame|table} <variable name> x=<column name> y=<column name> order=2
                    
                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,4,5,4,5
                    let df be dataframe x:x y:y
                    plot regplot dataframe df x=x y=y
                    plot regplot dataframe df x=x y=y order=2
                    """
                    if len(operand) < 3:
                        retR = "Error: Variable name required for regplot"
                    else:
                        df_name = operand[2]
                        # Extract kwargs for x and y from operands if provided
                        plot_kwargs = {}
                        if len(operand) > 3:
                            # Handle any positional kwargs (if needed)
                            pass
                        
                        # Check if x and y are in kwargs
                        if "x" not in kwargs or "y" not in kwargs:
                            retR = "Error: Both 'x' and 'y' parameters are required for regplot"
                        else:
                            plot_kwargs = {k: v for k, v in kwargs.items()}
                            # Convert string integers and booleans
                            for key in plot_kwargs:
                                if isinstance(plot_kwargs[key], str) and plot_kwargs[key].lower() in ["true", "false"]:
                                    plot_kwargs[key] = plot_kwargs[key].lower() == "true"
                                elif key in ["order"]:
                                    try:
                                        plot_kwargs[key] = int(plot_kwargs[key])
                                    except ValueError:
                                        pass
                            libsipy.plot.seaborn_regplot(self.data[df_name], **plot_kwargs)
                            retR = "Regplot plotted successfully for dataframe '%s'" % df_name
                else:
                    """
                    plot regplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name>
                    plot regplot {dataframe|df|frame|table} data=<variable name> x=<column name> y=<column name> order=2 scatter=true color=red
                    
                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,4,5,4,5
                    let df be dataframe x:x y:y
                    plot regplot dataframe data=df x=x y=y
                    plot regplot dataframe data=df x=x y=y order=2 scatter=true
                    """
                    if "x" not in kwargs or "y" not in kwargs:
                        retR = "Error: Both 'x' and 'y' parameters are required for regplot"
                    else:
                        df_name = kwargs["data"]
                        
                        # Extract and prepare plotting kwargs (keeping all parameters including x and y)
                        plot_kwargs = {k: v for k, v in kwargs.items() if k != "data"}
                        
                        # Convert string boolean values and integers to actual types
                        for key in plot_kwargs:
                            if isinstance(plot_kwargs[key], str) and plot_kwargs[key].lower() in ["true", "false"]:
                                plot_kwargs[key] = plot_kwargs[key].lower() == "true"
                            elif key in ["order"]:
                                try:
                                    plot_kwargs[key] = int(plot_kwargs[key])
                                except ValueError:
                                    pass
                        
                        libsipy.plot.seaborn_regplot(self.data[df_name], **plot_kwargs)
                        retR = "Regplot plotted successfully for dataframe '%s'" % df_name
            else:
                retR = "Error: Unsupported data type '%s' for regplot. Use: dataframe, df, frame, or table" % data_type
        elif plot_type in ["heatmap", "correlation"]:
            data_type = operand[1].lower() if len(operand) > 1 else None
            
            # Handle dataframe/df/frame/table data types
            if data_type in ["dataframe", "df", "frame", "table"]:
                if "data" not in kwargs:
                    """
                    plot heatmap {dataframe|df|frame|table} <variable name>
                    
                    Example:
                    read excel surdata from data/survival_dataset.xlsx data
                    plot heatmap dataframe surdata
                    """
                    if len(operand) < 3:
                        retR = "Error: Variable name required for heatmap"
                    else:
                        df_name = operand[2]
                        # Extract kwargs for x and y from operands if provided
                        plot_kwargs = {}
                        if len(operand) > 3:
                            # Handle any positional kwargs (if needed)
                            pass
                        correlations = self.data[df_name].corr(numeric_only=True)
                        libsipy.plot.seaborn_heatmap(correlations, **plot_kwargs)
                        retR = "Heatmap plotted successfully for dataframe '%s'" % df_name
                else:
                    """
                    plot heatmap {dataframe|df|frame|table} data=<variable name>
                    
                    Example:
                    read excel surdata from data/survival_dataset.xlsx data
                    plot heatmap dataframe data=surdata
                    """
                    df_name = kwargs["data"]
                    
                    # Extract and prepare plotting kwargs (keeping all parameters including x and y)
                    plot_kwargs = {k: v for k, v in kwargs.items() if k != "data"}
                    
                    # Convert string boolean values and integers to actual types
                    for key in plot_kwargs:
                        if isinstance(plot_kwargs[key], str) and plot_kwargs[key].lower() in ["true", "false"]:
                            plot_kwargs[key] = plot_kwargs[key].lower() == "true"
                        elif key in ["order"]:
                            try:
                                plot_kwargs[key] = int(plot_kwargs[key])
                            except ValueError:
                                pass
                    correlations = self.data[df_name].corr(numeric_only=True)
                    libsipy.plot.seaborn_heatmap(correlations, **plot_kwargs)
                    retR = "Heatmap plotted successfully for dataframe '%s'" % df_name
            else:
                retR = "Error: Unsupported data type '%s' for heatmap. Use: dataframe, df, frame, or table" % data_type
        else:
            retR = "Unknown plot type: %s. Currently supported: histplot, boxplot, scatterplot, regplot, heatmap" % plot_type
        
        print(retR)
        return retR
    
    def do_plugin(self, operand, kwargs):
        """!
        Executes analysis using plugin.

        Commands: 
            pg <plugin name> [keyword argument for the specfic plugin]
            pg <plugin name> purpose
            pg <plugin name> usage

        @return: String containing results of command execution
        """
        plugin_name = operand[0]
        retR = "Unknown plugin operation"
        if len(operand) == 1:
            # pg <plugin name> [keyword argument for the specfic plugin]
            self.sipy_pm.load_plugin(self.environment["plugin_directory"], plugin_name)
            try:
                retR = self.sipy_pm.execute_plugin(plugin_name, kwargs)
            finally:
                self.sipy_pm.unload_plugin(plugin_name)
        elif len(operand) == 2 and operand[1].lower() in ["purpose", "usage"]:
            self.sipy_pm.load_plugin(self.environment["plugin_directory"], plugin_name)
            try:
                if operand[1].lower() == "purpose":
                    retR = self.sipy_pm.get_purpose(plugin_name)
                else:
                    retR = self.sipy_pm.get_usage(plugin_name)
            finally:
                self.sipy_pm.unload_plugin(plugin_name)
        if isinstance(retR, list):
            for x in retR: print(x)
        elif isinstance(retR, dict):
            for key in retR: print("%s = %s" % (key, str(retR[key])))
        else:
            print(retR)
        return retR

    @staticmethod
    def _convert_options(kwargs, bool_keys=(), int_keys=()):
        """Convert string command options to typed values.

        Shared by the data import/export/profile handlers. Unknown
        options are rejected by the underlying API allow-lists.
        """
        options = dict(kwargs)
        for key in bool_keys:
            if key in options and isinstance(options[key], str):
                if options[key].lower() in ("true", "false"):
                    options[key] = options[key].lower() == "true"
                else:
                    raise ValueError(
                        "Option %s must be true or false" % key)
        for key in int_keys:
            if key in options and isinstance(options[key], str):
                if options[key].lower() == "none" and key == "indent":
                    options[key] = None
                    continue
                try:
                    options[key] = int(options[key])
                except ValueError:
                    raise ValueError(
                        "Option %s must be an integer" % key)
        return options

    def do_read(self, operand, kwargs):
        """!
        Read external data files into SiPy.

        Commands:
            read excel <variable_name> from <file_name> <sheet_name>
            read csv <variable_name> from <file_name>
            read csv <variable_name> from <URL>
            read {csv|tsv|excel|json} <variable_name> from <file_name> [key=value ...]

        Options are validated by libsipy.data_io.read_data; see
        docs/data_management.md. Legacy forms without options behave
        exactly as before.

        @return: String containing results of command execution
        """
        if len(operand) < 4 or operand[2].lower() != "from":
            raise ValueError(
                "Usage: read {csv|tsv|excel|json} <variable> from "
                "<file> [options]")
        format_name = operand[0].lower()
        variable_name = operand[1]
        source = operand[3]
        options = self._convert_options(
            kwargs, int_keys=("skip_rows", "nrows"))
        if format_name == "excel":
            if len(operand) > 5:
                raise ValueError("Unexpected extra operand: %s" % operand[5])
            if len(operand) == 5:
                if "sheet" in options:
                    raise ValueError(
                        "Sheet given both positionally and as sheet=")
                options["sheet"] = operand[4]
            df = libsipy.data_io.read_data(
                source, format="xlsx", **options)
            self.data[variable_name] = df
            if len(operand) == 5 and not kwargs:
                retR = "Read Excel: %s.%s into %s" % (
                    source, operand[4], variable_name)
            else:
                retR = "Read Excel: %s into %s (%d rows x %d columns)" % (
                    source, variable_name, len(df), len(df.columns))
        elif format_name in ("csv", "tsv", "json"):
            if len(operand) > 4:
                raise ValueError("Unexpected extra operand: %s" % operand[4])
            df = libsipy.data_io.read_data(
                source, format=format_name, **options)
            self.data[variable_name] = df
            if format_name == "csv" and not kwargs:
                retR = "Read CSV: %s into %s" % (source, variable_name)
            else:
                retR = "Read %s: %s into %s (%d rows x %d columns)" % (
                    format_name.upper(), source, variable_name,
                    len(df), len(df.columns))
        else:
            raise ValueError(
                "Unsupported import format: %s (supported: csv, tsv, "
                "excel, json)" % format_name)
        print(retR)
        return retR

    def do_write(self, operand, kwargs):
        """!
        Export a DataFrame variable to a file.

        Commands:
            write <variable_name> {csv|tsv|excel|json} <file_name> [key=value ...]

        Refuses to overwrite an existing file unless overwrite=true.
        The legacy `let <variable> csv <filename>` form is unchanged.

        @return: String containing results of command execution
        """
        if len(operand) != 3:
            raise ValueError(
                "Usage: write <variable> {csv|tsv|excel|json} <file> "
                "[options]")
        variable_name, format_name, destination = operand
        if variable_name not in self.data:
            raise ValueError("Unknown variable: %s" % variable_name)
        options = self._convert_options(
            kwargs, bool_keys=("index", "overwrite"),
            int_keys=("indent",))
        overwrite = options.pop("overwrite", False)
        path = libsipy.data_io.write_data(
            self.data[variable_name], destination,
            format=format_name.lower(), overwrite=overwrite, **options)
        retR = "%s written as %s to %s" % (
            variable_name, format_name.upper(), path)
        print(retR)
        return retR

    def do_profile(self, operand, kwargs):
        """!
        Inspect DataFrame schema, data quality and descriptive profile.

        Commands:
            profile <variable_name>
            profile {schema|missing|unique|describe} <variable_name> [top=<int>]
            profile duplicates <variable_name> [columns=<a,b> keep={first|last|none}]

        @return: String containing results of command execution
        """
        subcommands = ("schema", "missing", "unique", "duplicates",
                       "describe")
        if len(operand) == 1:
            action, variable_name = "full", operand[0]
        elif len(operand) == 2 and operand[0].lower() in subcommands:
            action, variable_name = operand[0].lower(), operand[1]
        else:
            raise ValueError(
                "Usage: profile [<schema|missing|unique|duplicates|"
                "describe>] <variable> [options]")
        if variable_name not in self.data:
            raise ValueError("Unknown variable: %s" % variable_name)
        df = self.data[variable_name]
        options = self._convert_options(kwargs, int_keys=("top",))
        if action == "schema":
            if options:
                raise ValueError("profile schema takes no options")
            retR = libsipy.data_profile.format_schema(
                libsipy.data_profile.schema(df))
        elif action == "missing":
            if options:
                raise ValueError("profile missing takes no options")
            report = libsipy.data_profile.missingness(df)
            lines = ["%s: missing=%d (%.1f%%)" % (
                c["name"], c["missing"], c["missing_pct"])
                for c in report["columns"]]
            lines.append("Missing cells: %d of %d (%.1f%%)" % (
                report["missing_cells"], report["total_cells"],
                report["missing_pct"]))
            retR = "\n".join(lines)
        elif action == "unique":
            if options:
                raise ValueError("profile unique takes no options")
            lines = []
            for c in libsipy.data_profile.uniqueness(df)["columns"]:
                if c.get("unsupported"):
                    lines.append("%s: unsupported (%s)"
                                 % (c["name"], c["unsupported"]))
                else:
                    lines.append(
                        "%s: distinct=%d singletons=%d distinct_ratio=%s"
                        % (c["name"], c["distinct"], c["singletons"],
                           c["distinct_ratio"]))
            retR = "\n".join(lines)
        elif action == "duplicates":
            unknown = set(options) - {"columns", "keep"}
            if unknown:
                raise ValueError("Unsupported option(s): %s"
                                 % ", ".join(sorted(unknown)))
            subset = None
            if "columns" in options:
                subset = [c.strip() for c in
                          str(options["columns"]).split(",") if c.strip()]
            report = libsipy.data_profile.duplicates(
                df, subset=subset, keep=options.get("keep", "first"))
            if report.get("unsupported"):
                retR = ("Duplicated rows (keep=%s, subset=%s): "
                        "unsupported (%s)" % (
                            report["keep"],
                            ",".join(report["subset"]) or "(none)",
                            report["unsupported"]))
            else:
                retR = ("Duplicated rows (keep=%s, subset=%s): %d; "
                        "rows in duplicate groups: %d" % (
                            report["keep"],
                            ",".join(report["subset"]) or "(none)",
                            report["duplicated_rows"],
                            report["rows_in_duplicate_groups"]))
        elif action == "describe":
            unknown = set(options) - {"top"}
            if unknown:
                raise ValueError("Unsupported option(s): %s"
                                 % ", ".join(sorted(unknown)))
            report = {"schema": libsipy.data_profile.schema(df),
                      "missingness": libsipy.data_profile.missingness(df),
                      "uniqueness": libsipy.data_profile.uniqueness(df),
                      "duplicates": libsipy.data_profile.duplicates(df),
                      "describe": libsipy.data_profile.describe_columns(
                          df, top_n=options.get("top", 5))}
            retR = libsipy.data_profile.format_profile(report)
        else:  # full
            unknown = set(options) - {"top", "columns"}
            if unknown:
                raise ValueError("Unsupported option(s): %s"
                                 % ", ".join(sorted(unknown)))
            subset = None
            if "columns" in options:
                subset = [c.strip() for c in
                          str(options["columns"]).split(",") if c.strip()]
            retR = libsipy.data_profile.format_profile(
                libsipy.data_profile.profile(
                    df, subset=subset, top_n=options.get("top", 5)))
        print(retR)
        return retR

    def do_regression(self, operand, kwargs):
        """!
        Performs regression(s).

        Commands:
            regress linear <dependent variable name> <independent variable name> [False for intercept=0]
            regress linear y=<dependent variable name> x=<independent variable name> intercept=<intercept flag>
            regress logistic <dependent variable name> <independent variable name>
            regress logistic y=<dependent variable name> x=<independent variable name>

        @return: String containing results of command execution
        """
        if operand[0].lower() in ["linear", "lin"]:
            if ("x" not in kwargs) and ("y" not in kwargs):
                # regress linear <dependent variable name> <independent variable name> [False for intercept=0]
                try: 
                    if operand[3] in [True, "True", "TRUE", "true", "T", "t", "Yes", "YES", "Y", "y"]:
                        add_intercept = True
                    elif operand[3] in [False, "False", "FALSE", "false", "F", "f", "No", "NO", "N", "n"]:
                        add_intercept = False
                    else:
                        add_intercept = True
                except IndexError: add_intercept = True
                y = self.data[operand[1]]
                X = self.data[operand[2]]
            else:
                # regress linear y=<dependent variable name> x=<independent variable name> intercept=<intercept flag>
                y = self.data[kwargs["y"]]
                X = self.data[kwargs["x"]]
                if "intercept" in kwargs:
                    intercept_value = str(kwargs["intercept"]).strip().lower()
                    if intercept_value in ["true", "t", "yes", "y", "1"]:
                        add_intercept = True
                    elif intercept_value in ["false", "f", "no", "n", "0"]:
                        add_intercept = False
                    else:
                        raise ValueError("intercept must be true or false")
                else:
                    add_intercept = True
            retR = libsipy.base.regressionLinear(X, y, add_intercept)
        elif operand[0].lower() in ["logistic", "log"]:
            if ("x" not in kwargs) and ("y" not in kwargs):
                # regress logistic <dependent variable name> <independent variable name>
                y = self.data[operand[1]]
                X = self.data[operand[2]]
            else:
                # regress logistic y=<dependent variable name> x=<independent variable name>
                y = self.data[kwargs["y"]]
                X = self.data[kwargs["x"]]
            retR = libsipy.base.regressionLogistic(X, y)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR.to_string() if hasattr(retR, "to_string") else retR)
        return retR

    def do_R_x(self, operand, kwargs):
        """!
        Perform

        Commands:

        @return: String containing results of command execution
        """
        df = self.data[kwargs["data"]]
        dependent_variable = kwargs["y"]
        if ("x" not in kwargs) or (kwargs["x"].lower() in ["none", "all"]):
             independent_variables = None
        else:
            independent_variables = [x.strip() for x in kwargs["x"].split(self.environment["separator"])]
        if operand[0].lower() in ["cloglog", "cll"]:
            """
            

            Example: 
            
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "cloglog_regression", self.environment["rscript_exe"]))
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_R_anova(self, operand, kwargs):
        """!
        Perform R-based ANOVA.

        Commands:
            ranova ancova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> covariates=<covariate 1>,<covariate 2>, ..., <covariate 3> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]
            ranova anova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]
            ranova kruskal data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]
            ranova mancova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> covariates=<covariate 1>,<covariate 2>, ..., <covariate 3> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]
            ranova manova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]
            ranova permutation data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]
            ranova welch data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

        @return: String containing results of command execution
        """
        df = self.data[kwargs["data"]]
        if operand[0].lower() in ["mancova", "manova"]:
            response = [x.strip() for x in kwargs["y"].split(self.environment["separator"])]
        else:
            response = kwargs["y"]
        print("Response: %s" % str(response))
        if ("x" not in kwargs) or (kwargs["x"].lower() in ["none", "all"]):
             factors = None
        else:
            factors = [x.strip() for x in kwargs["x"].split(self.environment["separator"])]
        print("Factors: %s" % (factors))
        if "covariates" in kwargs:
            covariates = [x.strip() for x in kwargs["covariates"].split(self.environment["separator"])]
            print("Covariates: %s" % str(covariates))
        else:
            covariates = []
        if ("posthoc" not in kwargs) or (kwargs["posthoc"].lower() == "all"):
             posthoc_tests = "all"
        elif kwargs["posthoc"].lower() == "none":
            posthoc_tests = []
        else:
            posthoc_tests = [x.strip() for x in kwargs["posthoc"].split(self.environment["separator"])]
        if "plots" in kwargs:
            plots = [x.strip() for x in kwargs["plots"].split(self.environment["separator"])]
        else:
            plots = []
        if operand[0].lower() == "ancova":
            """
            ranova ancova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> covariates=<covariate 1>,<covariate 2>, ..., <covariate 3> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            ranova ancova data=df y=yN x=yB,yC covariates=x1,x2 posthoc=lsd

            Example: 
            read excel surdata from data/survival_dataset.xlsx data
            ranova ancova data=surdata y=age x=stage covariates=biomarker_baseline posthoc=lsd
            ranova ancova data=surdata y=age x=stage covariates=biomarker_baseline,qol_baseline posthoc=lsd
            """
            retR = self._structured_lines(libsipy.r_wrap.anova_structured(df, response, factors, method="ancova", covariates=covariates, posthoc_tests=posthoc_tests, plots=plots, rscript_exe_path=self.environment["rscript_exe"]))
        elif operand[0].lower() == "anova":
            """
            ranova anova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            ranova anova data=df y=yN x=yC posthoc=lsd

            Example: 
            read excel surdata from data/survival_dataset.xlsx data
            ranova anova data=surdata y=age x=stage posthoc=lsd
            ranova anova data=surdata y=age x=stage,sex posthoc=lsd,tukey
            """
            retR = self._structured_lines(libsipy.r_wrap.anova_structured(df, response, factors, method="anova", covariates=covariates, posthoc_tests=posthoc_tests, plots=plots, rscript_exe_path=self.environment["rscript_exe"]))
        elif operand[0].lower() == "kruskal":
            """
            ranova kruskal data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            ranova kruskal data=df y=yN x=yC posthoc=lsd

            Example: 
            read excel surdata from data/survival_dataset.xlsx data
            ranova kruskal data=surdata y=age x=stage posthoc=lsd
            ranova kruskal data=surdata y=age x=stage,sex posthoc=lsd,tukey
            """
            retR = self._structured_lines(libsipy.r_wrap.anova_structured(df, response, factors, method="kruskal", covariates=covariates, posthoc_tests=posthoc_tests, plots=plots, rscript_exe_path=self.environment["rscript_exe"]))
        elif operand[0].lower() == "manova":
            """
            ranova manova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            ranova manova data=df y=yN,yB x=yC posthoc=perm

            Example: 
            read excel surdata from data/survival_dataset.xlsx data
            ranova manova data=surdata y=age,biomarker_baseline x=stage posthoc=lsd
            ranova manova data=surdata y=age,biomarker_baseline x=stage,sex posthoc=lsd,tukey
            """
            retR = libsipy.r_wrap.anova(df, response, factors, method="manova", covariates=covariates, posthoc_tests=posthoc_tests, plots=plots, rscript_exe_path=self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() == "mancova":
            """
            ranova mancova data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> covariates=<covariate 1>,<covariate 2>, ..., <covariate 3> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            ranova mancova data=df y=yN,yB x=yC covariates=x1,x2 posthoc=perm

            Example: 
            read excel surdata from data/survival_dataset.xlsx data
            ranova mancova data=surdata y=age,time_months x=stage covariates=biomarker_baseline posthoc=lsd
            ranova mancova data=surdata y=age,time_months x=stage,sex covariates=biomarker_baseline,qol_baseline posthoc=lsd,tukey
            """
            retR = libsipy.r_wrap.anova(df, response, factors, method="mancova", covariates=covariates, posthoc_tests=posthoc_tests, plots=plots, rscript_exe_path=self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() == "permutation":
            """
            ranova permutation data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            ranova permutation data=df y=yN x=yC posthoc=wilconox

            Example: 
            read excel surdata from data/survival_dataset.xlsx data
            ranova permutation data=surdata y=age x=stage posthoc=wilcoxon
            ranova permutation data=surdata y=age x=stage,sex posthoc=wilcoxon,tukey
            """
            retR = libsipy.r_wrap.anova(df, response, factors, method="permutation", covariates=covariates, posthoc_tests=posthoc_tests, plots=plots, rscript_exe_path=self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() == "welch":
            """
            ranova welch data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n> [posthoc=<posthoc test 1>,<posthoc test 2>, ..., <posthoc test 3>] [plots=<plots 1>, <plots 2>, ..., <plots 3>]

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            ranova welch data=df y=yN x=yC posthoc=pairwise

            Example: 
            read excel surdata from data/survival_dataset.xlsx data
            ranova welch data=surdata y=age x=stage posthoc=pairwise
            """
            retR = self._structured_lines(libsipy.r_wrap.anova_structured(df, response, factors, method="welch", covariates=covariates, posthoc_tests=posthoc_tests, plots=plots, rscript_exe_path=self.environment["rscript_exe"]))
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_R_regression(self, operand, kwargs):
        """!
        Performs R-based regression(s).

        Commands: 
            rregress {decision_tree|dt} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress {elasticnet|elastic|enet} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress {gradient_boosting|gb} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress hurdle data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress lasso data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress {lm|linear|lin} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress {negbinom|negbi|nb data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress poisson data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress probit data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress {randomforest|rf} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress svm data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress svr data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>
            rregress zeroinfl data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

        @return: String containing results of command execution
        """
        df = self.data[kwargs["data"]]
        dependent_variable = kwargs["y"]
        if ("x" not in kwargs) or (kwargs["x"].lower() in ["none", "all"]):
             independent_variables = None
        else:
            independent_variables = [x.strip() for x in kwargs["x"].split(self.environment["separator"])]
        if operand[0].lower() in ["cloglog", "cll"]:
            """
            rregress {cloglog|cll} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress cloglog data=df y=yB x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "cloglog_regression", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["decision_tree", "dt"]:
            """
            rregress {decision_tree|dt} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress decision_tree data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "decision_tree", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["elasticnet", "elastic", "enet"]:
            """
            rregress {elasticnet|elastic|enet} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress elasticnet data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "elasticnet", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["gamma"]:
            """
            rregress gamma data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress gamma data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "gamma_regression", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["gradient_boosting", "gb"]:
            """
            rregress {gradient_boosting|gb} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress gradient_boosting data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "gradient_boosting", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["hurdle"]:
            """
            rregress hurdle data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress hurdle data=df y=yB x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "hurdle", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["inversegaussian", "igaussian"]:
            """
            rregress {inversegaussian|igaussian} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress inversegaussian data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "inverse_gaussian", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["lasso"]:
            """
            rregress lasso data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress lasso data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "lasso", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["lm", "linear", "lin"]:
            """
            rregress {lm|linear|lin} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress lm data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "lm", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["multinom"]:
            """
            rregress multinom data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress multinom data=df y=yC x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "multinom", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["negbinom", "negbi", "nb"]:
            """
            rregress {negbinom|negbi|nb} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress negbinom data=df y=yB x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "negbinom", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["poisson"]:
            """
            rregress poisson data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress poisson data=df y=yB x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "poisson", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["polr"]:
            """
            rregress polr data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress polr data=df y=yC x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "polr", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["probit"]:
            """
            rregress probit data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress probit data=df y=yB x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "probit_regression", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["quasibinom", "qbinom", "qb"]:
            """
            rregress {quasibinom|qbinom|qb} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress quasibinom data=df y=yB x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "quasi_binomial", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["quasipoisson", "qpoisson", "qp"]:
            """
            rregress {quasipoisson|qpoisson|qp} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress quasipoisson data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "quasi_poisson", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["randomforest", "rf"]:
            """
            rregress {randomforest|rf} data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress randomforest data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "randomforest", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["svm"]:
            """
            rregress svm data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress svm data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "svm", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["svr"]:
            """
            rregress svr data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress svr data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "svr", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        elif operand[0].lower() in ["tweedie"]:
            """
            rregress tweedie data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress tweedie data=df y=yN x=x1,x2,x3,x4,x5
            """
            retR = self._structured_lines(libsipy.r_wrap.regression_structured(df, dependent_variable, independent_variables, "tweedie_regression", self.environment["rscript_exe"]))
        elif operand[0].lower() in ["zeroinfl"]:
            """
            rregress zeroinfl data=<dataframe> y=<dependent variable> x=<independent variable 1>,<independent variable 2>, ..., <independent variable n>

            Example: 
            let yN be clist 1.2, 2.3, 3.1, 4.8, 5.6, 6.2, 7.9, 8.4, 9.7, 10.5
            let yB be dlist 1, 0, 1, 0, 1, 0, 1, 1, 0, 1
            let yC be slist A, B, C, A, B, C, A, B, C, A
            let x1 be clist 2, 3, 5, 7, 11, 13, 17, 19, 23, 29
            let x2 be clist 1, 4, 9, 16, 25, 36, 49, 64, 81, 100
            let x3 be clist 5, 8, 6, 10, 12, 14, 18, 20, 24, 30
            let x4 be clist 3.1, 5.2, 2.7, 8.6, 9.1, 4.4, 7.8, 6.5, 10.2, 11.3
            let x5 be clist 100, 90, 80, 70, 60, 50, 40, 30, 20, 10
            let df be dataframe yN:yN yB:yB yC:yC x1:x1 x2:x2 x3:x3 x4:x4 x5:x5
            rregress zeroinfl data=df y=yB x=x1,x2,x3,x4,x5
            """
            retR = libsipy.r_wrap.regression(df, dependent_variable, independent_variables, "zeroinfl", self.environment["rscript_exe"])
            retR = "\n".join(retR)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_R_survival(self, operand, kwargs):
        """!
        Performs R-based survival analysis.

        Commands: 
            rsurvival {km|kaplan|kaplan-meier}      data=<dataframe> time=<time> event=<event> [group=<group>]
            rsurvival {logrank|log-rank}            data=<dataframe> time=<time> event=<event> group=<group>
            rsurvival {cox|coxph}                   data=<dataframe> time=<time> event=<event> covariates=<cov1,cov2,...>
            rsurvival {aft}                         data=<dataframe> time=<time> event=<event> covariates=<cov1,cov2,...>
            rsurvival {intcens|interval-censored}   data=<dataframe> time1=<time1> time2=<time2> event=<event> [group=<group>]
            rsurvival {ltcox|left-truncated-cox}    data=<dataframe> entry=<entry> time=<time> event=<event> covariates=<cov1,cov2,...>
            rsurvival {expaft|exponential-aft}      data=<dataframe> time=<time> event=<event> covariates=<cov1,cov2,...>
            rsurvival {coxint|cox-interaction}      data=<dataframe> time=<time> event=<event> covariates=<cov1:cov2,...>
            rsurvival {frailtycox|frailty-cox}      data=<dataframe> time=<time> event=<event> group=<frailty_group> covariates=<...>
            rsurvival {tdcox|time-dependent-cox}    data=<dataframe> time=<time> event=<event> covariates=<timevarying,...>
            rsurvival {competing|competing-risks}   data=<dataframe> time=<time> event=<event> cause=<cause> [covariates=<...>] [group=<group>]
            rsurvival {intnp|interval-np}           data=<dataframe> time1=<time1> time2=<time2> event=<event> group=<group>
            rsurvival {intpar|interval-par}         data=<dataframe> time1=<time1> time2=<time2> event=<event> covariates=<...> [dist=<weibull|lognormal|...>]
            rsurvival {intsp|interval-sp}           data=<dataframe> time1=<time1> time2=<time2> event=<event> covariates=<...>
            rsurvival {int-aft|interval-aft}        data=<dataframe> time1=<time1> time2=<time2> event=<event> covariates=<...>

        @return: String containing results of command execution
        """
        df = self.data[kwargs["data"]]

        time = kwargs.get("time")
        event = kwargs.get("event")
        group = kwargs.get("group", None)

        entry = kwargs.get("entry", None)      
        time1 = kwargs.get("time1", None)       
        time2 = kwargs.get("time2", None)       
        cause = kwargs.get("cause", None)       
        dist  = kwargs.get("dist", None)        

        covariates = kwargs.get("covariates", None)
        if isinstance(covariates, str):
            covariates = [x.strip() for x in kwargs["covariates"].split(self.environment["separator"]) if x.strip()]

        op = operand[0].lower()

        if op in ["km", "kaplan", "kaplan-meier"]:
            """
            rsurvival {km|kaplan|kaplan-meier} data=<dataframe> time=<time> event=<event> [group=<group>]

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival km data=surdata time=time_months event=status group=arm

            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival km data=df time=time event=event group=group
            """
            retR = self._structured_lines(libsipy.r_wrap.survival_analysis_structured(
                df,
                time=time,
                event=event,
                time2=time2,
                method="kaplan-meier",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            ))

        elif op in ["logrank", "log-rank"]:
            """
            rsurvival {logrank|log-rank} data=<dataframe> time=<time> event=<event> group=<group>

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival logrank data=surdata time=time_months event=status group=arm

            or 

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival logrank data=df time=time event=event group=group
            """
            retR = self._structured_lines(libsipy.r_wrap.survival_analysis_structured(
                df,
                time=time,
                event=event,
                time2=time2,
                method="log-rank",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            ))

        elif op in ["cox", "coxph"]:
            """
            rsurvival {cox|coxph} data=<dataframe> time=<time> event=<event> covariates=<cov1,cov2,...>

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival cox data=surdata time=time_months event=status covariates=age,sex,stage

            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival cox data=df time=time event=event covariates=age,sex
            """
            retR = self._structured_lines(libsipy.r_wrap.survival_analysis_structured(
                df,
                time=time,
                event=event,
                time2=time2,
                method="cox",
                group=group,  
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            ))

        elif op in ["aft"]:
            """
            rsurvival aft data=<dataframe> time=<time> event=<event> covariates=<cov1,cov2,...>

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival aft data=surdata time=time_months event=status covariates=arm,age,sex,stage,biomarker_baseline,qol_baseline dist=weibull
            
            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival aft data=df time=time event=event covariates=group,age,sex dist=weibull
            """
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time,
                event=event,
                time2=time2,
                method="aft",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"],
                dist=dist
            )
            retR = "\n".join(retR)

        elif op in ["intcens", "interval-censored"]:
            """
            rsurvival {intcens|interval-censored} data=<dataframe> time1=<time1> time2=<time2> event=<event> [group=<group>]

            Example:
            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival intcens data=df time1=time1 time2=time2 event=event group=group
            """
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time1,     
                event=event,
                time2=time2,     
                method="interval-censored",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            )
            retR = "\n".join(retR)

        elif op in ["ltcox", "left-truncated-cox"]:
            """
            rsurvival {ltcox|left-truncated-cox} data=<dataframe> entry=<entry> time=<time> event=<event> covariates=<cov1,cov2,...>

            Example:
            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival ltcox data=df entry=entry time=time event=event covariates=group,age,sex
            """
            
            retR = self._structured_lines(libsipy.r_wrap.survival_analysis_structured(
                df,
                time=time,
                event=event,
                time2=time2,
                method="left-truncated-cox",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            ))

        elif op in ["expaft", "exponential-aft"]:
            """
            rsurvival {expaft|exponential-aft} data=<dataframe> time=<time> event=<event> covariates=<cov1,cov2,...>

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival expaft data=surdata time=time_months event=status covariates=arm,age,sex,stage

            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival expaft data=df time=time event=event covariates=group,age,sex
            """
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time,
                event=event,
                time2=time2,
                method="exponential-aft",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            )
            retR = "\n".join(retR)

        elif op in ["coxint", "cox-interaction"]:
            """
            rsurvival {coxint|cox-interaction} data=<dataframe> time=<time> event=<event> covariates=<cov1:cov2,...>

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival coxint data=surdata time=time_months event=status covariates=age,sex,stage, arm:age

            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival coxint data=df time=time event=event covariates=age,sex, group:age,group:sex

            """
            retR = self._structured_lines(libsipy.r_wrap.survival_analysis_structured(
                df,
                time=time,
                event=event,
                time2=time2,
                method="cox-interaction",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            ))

        elif op in ["frailtycox", "frailty-cox"]:
            """
            rsurvival {frailtycox|frailty-cox} data=<dataframe> time=<time> event=<event> group=<frailty_group> covariates=<cov1,cov2,...>

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival frailtycox data=surdata time=time_months event=status group=center covariates=age,sex,stage

            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival frailtycox data=df time=time event=event group=group covariates=age,sex
            """
            retR = self._structured_lines(libsipy.r_wrap.survival_analysis_structured(
                df,
                time=time,
                event=event,
                time2=time2,
                method="frailty-cox",
                group=group,  
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            ))

        elif op in ["tdcox", "time-dependent-cox"]:
            """
            rsurvival {tdcox|time-dependent-cox} data=<dataframe> time=<time> event=<event> covariates=<timevarying,...>

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival tdcox data=surdata time=time_months event=status group=arm covariates=treatment_td,age,sex

            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival tdcox data=df time=time event=event group=group covariates=age,sex
            """
            retR = self._structured_lines(libsipy.r_wrap.survival_analysis_structured(
                df,
                time=time,
                event=event,
                time2=time2,
                method="time-dependent-cox",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            ))

        elif op in ["competing", "competing-risks"]:
            """
            rsurvival {competing|competing-risks} data=<dataframe> time=<time> event=<event> cause=<cause> [covariates=<...>] [group=<group>]

            Example:
            read excel surdata from data/survival_dataset.xlsx data
            rsurvival competing data=surdata time=time_months event=status cause=cause group=arm covariates=age,sex

            or

            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival competing data=df time=time event=event cause=event group=group covariates=age,sex
            """
            
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time,
                event=event,
                time2=time2,
                method="competing-risks",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"],
                cause=cause
            )
            retR = "\n".join(retR)

        elif op in ["intnp", "interval-np"]:
            """
            rsurvival {intnp|interval-np} data=<dataframe> time1=<time1> time2=<time2> event=<event> group=<group>

            Example:
            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival intnp data=df time1=time1 time2=time2 event=event group=group
            """
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time1,
                event=event,
                time2=time2,
                method="interval-np",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            )
            retR = "\n".join(retR)

        elif op in ["intpar", "interval-par"]:
            """
            rsurvival {intpar|interval-par} data=<dataframe> time1=<time1> time2=<time2> event=<event> covariates=<...> [dist=<weibull|lognormal|loglogistic|exponential>]

            Example:
            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival intpar data=df time1=time1 time2=time2 event=event covariates=group,age,sex dist=weibull
            """
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time1,
                event=event,
                time2=time2,
                method="interval-par",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"],
                dist=dist
            )
            retR = "\n".join(retR)

        elif op in ["intsp", "interval-sp"]:
            """
            rsurvival {intsp|interval-sp} data=<dataframe> time1=<time1> time2=<time2> event=<event> covariates=<...>

            Example:
            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival intsp data=df time1=time1 time2=time2 event=event covariates=group,age,sex
            """
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time1,
                event=event,
                time2=time2,
                method="interval-sp",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            )
            retR = "\n".join(retR)

        elif op in ["int-aft", "interval-aft"]:
            """
            rsurvival {int-aft|interval-aft} data=<dataframe> time1=<time1> time2=<time2> event=<event> covariates=<...>

            Example:
            let entry be clist 0,1,2,0,3,1,2,0,4,1
            let time be clist 5,6,6,2,4,3,10,12,8,9
            let time1 be clist 1,2,2,0,4,3,5,0,6,5
            let time2 be clist 3,4,4,2,5,5,6,2,7,6
            let event be dlist 1,1,0,1,1,0,1,0,1,1
            let group be slist A,A,A,B,B,B,A,B,B,A
            let age be clist 30,45,38,50,60,41,33,55,48,36
            let sex be slist M,F,M,F,F,M,M,F,M,F
            let df be dataframe entry:entry time:time time1:time1 time2:time2 event:event group:group age:age sex:sex
            rsurvival int-aft data=df time1=time1 time2=time2 event=event covariates=group,age,sex
            """
            retR = libsipy.r_wrap.survival_analysis(
                df,
                time=time1,
                event=event,
                time2=time2,
                method="interval-aft",
                group=group,
                covariates=covariates,
                rscript_exe_path=self.environment["rscript_exe"]
            )
            retR = "\n".join(retR)

        else: 
            retR = "Unknown sub-operation: %s" % op

        print(retR)
        return retR

    def do_script(self, operand, kwargs):
        """!
        Performs scripting platform operations

        Commands: 
            script execute <file path to script>
            script execute file=<file path to script>
            script merge <file path to script> <merged output file name>
            script merge file=<file path to script> output=<merged output file name>
            script read <file path to script>
            script read file=<file path to script>

        @return: String containing results of command execution
        """
        if not operand:
            raise CommandParseError("Missing script sub-operation")

        option = operand[0].lower()
        if option not in ["execute", "merge", "read"]:
            return "Unknown sub-operation: %s" % option

        positional = operand[1:]
        if option in ["execute", "read"]:
            if positional and kwargs:
                raise CommandParseError(
                    "Conflicting positional and keyword arguments for script %s"
                    % option
                )
            if len(positional) > 1:
                raise CommandParseError(
                    "Unexpected positional argument for script %s: %s"
                    % (option, positional[1])
                )
            unexpected_kwargs = sorted(set(kwargs) - {"file"})
            if unexpected_kwargs:
                raise CommandParseError(
                    "Unexpected keyword argument for script %s: %s"
                    % (option, unexpected_kwargs[0])
                )
            if positional:
                scriptfile = positional[0].strip()
            elif "file" in kwargs:
                scriptfile = kwargs["file"]
            else:
                raise CommandParseError(
                    "Missing script filename for script %s" % option
                )
            if not isinstance(scriptfile, str) or not scriptfile.strip():
                raise CommandParseError(
                    "Empty script filename for script %s" % option
                )

            scriptfile = os.path.abspath(scriptfile)
            print(scriptfile)
            operation = "script_execute" if option == "execute" else "script_read"
            retR = self.runScript(scriptfile, operation)
        else:
            if positional and kwargs:
                raise CommandParseError(
                    "Conflicting positional and keyword arguments for script merge"
                )
            if len(positional) > 2:
                raise CommandParseError(
                    "Unexpected positional argument for script merge: %s"
                    % positional[2]
                )
            unexpected_kwargs = sorted(set(kwargs) - {"file", "output"})
            if unexpected_kwargs:
                raise CommandParseError(
                    "Unexpected keyword argument for script merge: %s"
                    % unexpected_kwargs[0]
                )
            if positional:
                if len(positional) < 2:
                    raise CommandParseError(
                        "Missing merge output filename for script merge"
                    )
                scriptfile = positional[0].strip()
                outputfile = positional[1].strip()
            else:
                if "file" not in kwargs:
                    raise CommandParseError(
                        "Missing script filename for script merge"
                    )
                if "output" not in kwargs:
                    raise CommandParseError(
                        "Missing merge output filename for script merge"
                    )
                scriptfile = kwargs["file"]
                outputfile = kwargs["output"]
            if not isinstance(scriptfile, str) or not scriptfile.strip():
                raise CommandParseError("Empty script filename for script merge")
            if not isinstance(outputfile, str) or not outputfile.strip():
                raise CommandParseError("Empty merge output filename for script merge")

            scriptfile = os.path.abspath(scriptfile)
            print(scriptfile)
            retR = self.runScript(scriptfile, "script_merge")
            with open(os.path.abspath(outputfile), "w", encoding="utf-8") as f:
                for line in retR:
                    f.write(line + "\n")
        # print(retR)
        return retR

    def do_set(self, operand, kwargs):
        """!
        Set / change various status of the SiPy.

        Commands: 
            set current_directory <new current directory>
            set plugin_suppress {True|False}
            set prompt <new prompt>
            set separator <new separator>
            set timing {True|False}

        @return: String containing results of command execution
        """
        if operand[0].lower() in ["current_directory", "cwd"]:
            # set current_directory <new current directory>
            old = self.environment["cwd"]
            self.environment["cwd"] = operand[1]
            retR = "set cwd from %s to %s" % (old, operand[1])
        elif operand[0].lower() in ["plugin_suppress"]:
            if operand[1].lower() in ["false", "f", "no", "n"]: suppress = False
            else: suppress = True
            self.environment["plugin_suppress"] = suppress
            self.sipy_pm.suppress = suppress
            retR = "set plugin_suppress to %s" % suppress
        elif operand[0].lower() in ["prompt"]:
            # set prompt <new prompt>
            old = self.environment["prompt"]
            self.environment["prompt"] = operand[1]
            retR = "set prompt from %s to %s" % (old, operand[1])
        elif operand[0].lower() in ["separator", "sep"]:
            # set seperator <new separator>
            old = self.environment["separator"]
            self.environment["separator"] = operand[1]
            retR = "set separator from %s to %s" % (old, operand[1])
        elif operand[0].lower() in ["timing"]:
            if operand[1].lower() in ["false", "f", "no", "n"]: timing = False
            else: timing = True
            self.environment["timing"] = timing
            retR = "set timing to %s" % timing
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_show(self, operand, kwargs):
        """!
        Show various status of the SiPy.

        Commands: 
            show data [variable name]
            show {available_plugins|environment|history|modules}
            show item <history number>
            show result
            show timestamp

        @return: String containing results of command execution
        """
        if operand[0].lower() in ["available_plugins", "aplug", "a"]:
            # show available_plugins
            print("List of Available Plugins:")
            retR = self.available_plugins
            for plugin in self.available_plugins: print(plugin)
        elif operand[0].lower() in ["data", "d"]:
            # show data [variable name]
            if len(operand) == 1: 
                # show data
                for x in self.data: 
                    retR = self.data
                    print("%s: %s" % (str(x), str(self.data[x])))
            else: 
                # show data <variable name>
                item = str(operand[1])
                retR = {item: self.data[item]}
                print("%s: %s" % (item, str(retR[item])))
        elif operand[0].lower() in ["history", "hist", "h"]:
            # show history
            for x in self.history: 
                retR = self.history
                print("%s: %s" % (str(x), str(self.history[x])))
        elif operand[0].lower() in ["timestamp", "ts", "t"]:
            # show timestamp
            for x in self.timestamp: 
                retR = self.timestamp
                print("%s: %s" % (str(x), str(self.timestamp[x])))
        elif operand[0].lower() in ["environment", "env", "e"]:
            # # show environment
            for x in self.environment: 
                retR = self.environment
                print("%s: %s" % (str(x), str(self.environment[x])))
        elif operand[0].lower() in ["item", "i"]:
            # show item <history number>
            item = str(int(operand[1]))
            try:
                retR = ["Command: %s" % (str(self.history[item])),
                        "Result: %s" % (str(self.result[item])),
                        "Timestamp: %s" % (str(self.timestamp[item]))]
                print(retR[0])
                print(retR[1])
                print(retR[2])
                retR = "\n".join(retR)
            except KeyError:
                retR = "Item %s not found" % item
        elif operand[0].lower() in ["modules", "mod", "m"]:
            # show modules
            print("List of Available Modules:")
            retR = self.modules
            for module in self.modules: print(module)
        elif operand[0].lower() in ["result", "r"]:
            # show result
            retR = self.result
            for x in self.result:
                print("%s: %s" % (str(x), str(self.result[x])))
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        return retR

    def do_systest(self, operand, kwargs):
        """!
        Test SiPy system.

        Commands: 
            systest plugin_system

        @return: String containing results of command execution
        """
        if operand[0].lower() in ["plugin_system"]:
            # systest plugin_system
            kwargs["operation"] = "print"
            kwargs["name"] = "Alice"
            kwargs["age"] = 30
            self.sipy_pm.load_plugin(self.environment["plugin_directory"], "sample_plugin")
            try:
                retR = self.sipy_pm.execute_plugin("sample_plugin", kwargs)
            finally:
                self.sipy_pm.unload_plugin("sample_plugin")  # Unload the plugin
            retR = "Plugin system tested"
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_ttest(self, operand, kwargs):
        """!
        Performs Student's t-test(s) on values.

        Commands:
            ttest 1s {list|series|tuple|vector} <variable name> <population mean>
            ttest 1s {list|series|tuple|vector} data=<variable name> mu=<population mean>
            ttest 1s {dataframe|df|frame|table} wide <variable name> <series name> <population mean>
            ttest 1s {dataframe|df|frame|table} wide data=<variable name>.<series name> mu=<population mean>
            
            ttest 2se {list|series|tuple|vector} <variable name A> <variable name B>
            ttest 2se {list|series|tuple|vector} data=<variable name A>,<variable name B>
            ttest 2se {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            ttest 2se {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            ttest 2su {list|series|tuple|vector} <variable name A> <variable name B>
            ttest 2su {list|series|tuple|vector} data=<variable name A>,<variable name B>
            ttest 2su {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            ttest 2su {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            ttest mwu {list|series|tuple|vector} <variable name A> <variable name B>
            ttest mwu {list|series|tuple|vector} data=<variable name A>,<variable name B>
            ttest mwu {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            ttest mwu {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>
            
            ttest paired {list|series|tuple|vector} <variable name A> <variable name B>
            ttest paired {list|series|tuple|vector} data=<variable name A>,<variable name B>
            ttest paired {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            ttest paired {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

            ttest tost {list|series|tuple|vector} <variable name A> <variable name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]
            ttest tost {list|series|tuple|vector} data=<variable name A>,<variable name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]
            ttest tost {dataframe|df|frame|table} wide <variable name> <series name A> <series name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]
            ttest tost {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]

            ttest wilcoxon {list|series|tuple|vector} <variable name A> <variable name B>
            ttest wilcoxon {list|series|tuple|vector} data=<variable name A>,<variable name B>
            ttest wilcoxon {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>
            ttest wilcoxon {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

        @return: String containing results of command execution
        """
        data_type = operand[1].lower()
        if operand[0].lower() in ["1s", "1sample"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    ttest 1s {list|series|tuple|vector} <variable name> <population mean>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    ttest 1s list x 4
                    """
                    data_values = self.data[operand[2]]
                    mu = float(operand[3])
                else: 
                    """
                    ttest 1s {list|series|tuple|vector} data=<variable name> mu=<population mean>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    ttest 1s list data=x mu=4
                    """
                    data_values = self.data[kwargs["data"]]
                    mu = kwargs["mu"]
                retR = libsipy.base.tTest1Sample(data_values, mu)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest1Sample", "ttest", retR))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    ttest 1s {dataframe|df|frame|table} wide <variable name> <series name> <population mean>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest 1s dataframe wide z x 5
                    """
                    data_values = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    mu = float(operand[5])
                else:
                    """
                    ttest 1s {dataframe|df|frame|table} wide data=<variable name>.<series name> mu=<population mean>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest 1s dataframe wide data=z.x mu=5
                    """
                    d = [x.strip() for x in kwargs["data"].split(".")]
                    data_values = libsipy.data_wrangler.df_extract(df=self.data[d[0]], columns=d[1], rtype="list")
                    mu = kwargs["mu"]
                retR = libsipy.base.tTest1Sample(data_values, mu)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest1Sample", "ttest", retR))
        elif operand[0].lower() in ["2se", "2sample_equal"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    ttest 2se {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest 2se list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    ttest 2se {list|series|tuple|vector} data=<variable name A><variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest 2se list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.tTest2SampleEqual(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest2SampleEqual", "ttest", retR))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    ttest 2se {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest 2se dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    ttest 2se {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest 2se dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.tTest2SampleEqual(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest2SampleEqual", "ttest", retR))
        elif operand[0].lower() in ["2su", "2sample_unequal"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    ttest 2su {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest 2su list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    ttest 2su {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest 2su list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.tTest2SampleUnequal(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest2SampleUnequal", "ttest", retR))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    ttest 2su {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest 2su dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    ttest 2su {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest 2su dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.tTest2SampleUnequal(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest2SampleUnequal", "ttest", retR))
        elif operand[0].lower() in ["mwu", "mannwhitney"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    ttest mwu {list|series|tuple|vector} <variable name A> <variable name B>
                    
                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest mwu list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    ttest mwu {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest mwu list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.mannWhitneyU(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    ttest mwu {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest mwu dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    ttest mwu {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest mwu dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.mannWhitneyU(data_valuesA, data_valuesB)
        elif operand[0].lower() in ["paired", "dependent"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    ttest paired {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest paired list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    ttest paired {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest paired list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.tTest2SamplePaired(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest2SamplePaired", "ttest", retR))
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    ttest paired {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest paired dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    ttest paired {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest paired dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.tTest2SamplePaired(data_valuesA, data_valuesB)
                self._store_structured(libsipy.python_adapters._table_envelope("tTest2SamplePaired", "ttest", retR))
        elif operand[0].lower() in ["tost"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    ttest tost {list|series|tuple|vector} <variable name A> <variable name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest tost list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    ttest tost {list|series|tuple|vector} data=<variable name A>,<variable name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest tost list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.TOST(data_valuesA, data_valuesB, bound=(float(kwargs["bound"]) if "bound" in kwargs else None), paired=str(kwargs.get("paired", "false")).strip().lower() in ["true", "t", "yes", "y", "1"], correction=str(kwargs.get("correction", "false")).strip().lower() in ["true", "t", "yes", "y", "1"])
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    ttest tost {dataframe|df|frame|table} wide <variable name> <series name A> <series name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest tost dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    ttest tost {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B> bound=<equivalence margin> [paired=true|false] [correction=true|false]

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest tost dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.TOST(data_valuesA, data_valuesB, bound=(float(kwargs["bound"]) if "bound" in kwargs else None), paired=str(kwargs.get("paired", "false")).strip().lower() in ["true", "t", "yes", "y", "1"], correction=str(kwargs.get("correction", "false")).strip().lower() in ["true", "t", "yes", "y", "1"])
        elif operand[0].lower() in ["wilcoxon"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    """
                    ttest wilcoxon {list|series|tuple|vector} <variable name A> <variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest wilcoxon list x y
                    """
                    data_valuesA = self.data[operand[2]]
                    data_valuesB = self.data[operand[3]]
                else:
                    """
                    ttest wilcoxon {list|series|tuple|vector} data=<variable name A>,<variable name B>

                    Example:
                    let x be list 2,3,4,5,6,7,8,9
                    let y be list 3,4,5,6,7,8,9,10
                    ttest wilcoxon list data=x,y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_valuesA = self.data[datavar[0]]
                    data_valuesB = self.data[datavar[1]]
                retR = libsipy.base.wilcoxon(data_valuesA, data_valuesB)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    """
                    ttest wilcoxon {dataframe|df|frame|table} wide <variable name> <series name A> <series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest wilcoxon dataframe wide z x y
                    """
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[4], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[operand[3]], columns=operand[5], rtype="list")
                else:
                    """
                    ttest wilcoxon {dataframe|df|frame|table} wide data=<variable name>.<series name A>,<variable name>.<series name B>

                    Example:
                    let x be list 1,2,3,4,5
                    let y be list 2,3,4,5,6
                    let z be dataframe x:x y:y
                    ttest wilcoxon dataframe wide data=z.x,z.y
                    """
                    datavar = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    dA = [x.strip() for x in datavar[0].split(".")]
                    dB = [x.strip() for x in datavar[1].split(".")]
                    data_valuesA = libsipy.data_wrangler.df_extract(df=self.data[dA[0]], columns=dA[1], rtype="list")
                    data_valuesB = libsipy.data_wrangler.df_extract(df=self.data[dB[0]], columns=dB[1], rtype="list")
                retR = libsipy.base.wilcoxon(data_valuesA, data_valuesB)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR.to_string() if hasattr(retR, "to_string") else retR)
        return retR

    def do_variance(self, operand, kwargs):
        """!
        Performs test for equality of variances of samples.

        Commands:
            variance bartlett {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N>
            variance bartlett {list|series|tuple|vector} data=<variable name 1>;<variable name 2>; ... ;<variable name N>
            variance bartlett {dataframe|df|frame|table} wide <variable name>
            variance bartlett {dataframe|df|frame|table} wide data=<variable name>
            
            variance fligner {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N>
            variance fligner {list|series|tuple|vector} data=<variable name 1>;<variable name 2>; ... ;<variable name N>
            variance fligner {dataframe|df|frame|table} wide <variable name>
            variance fligner {dataframe|df|frame|table} wide data=<variable name>

            variance levene {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N> [center=mean|median|trimmed]
            variance levene {list|series|tuple|vector} data=<variable name 1>;<variable name 2>; ... ;<variable name N> [center=mean|median|trimmed]
            variance levene {dataframe|df|frame|table} wide <variable name> [center=mean|median|trimmed]
            variance levene {dataframe|df|frame|table} wide data=<variable name> [center=mean|median|trimmed]

        @return: String containing results of command execution
        """
        data_type = operand[1].lower()
        if operand[0].lower() in ["bartlett"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    # variance bartlett {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N>
                    data_values = [self.data[operand[i]] for i in range(2, len(operand))]
                else:
                    # variance bartlett {list|series|tuple|vector} data=<variable name 1>;<variable name 2>; ... ;<variable name N>
                    varNs = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_values = [self.data[var] for var in varNs]
                result = libsipy.base.BartlettTest(data_values)
                retR = "Statistic = %.3f; p-value = %s" % (result.statistic, result.pvalue)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    # variance bartlett {dataframe|df|frame|table} wide <variable name>
                    data_values = libsipy.data_wrangler.df_extract(self.data[operand[3]], columns="all", rtype="list")
                else:
                    # variance bartlett {dataframe|df|frame|table} wide data=<variable name>
                    data_values = libsipy.data_wrangler.df_extract(self.data[kwargs["data"]], columns="all", rtype="list")
                result = libsipy.base.BartlettTest(data_values)
                retR = "Statistic = %.3f; p-value = %s" % (result.statistic, result.pvalue)
        elif operand[0].lower() in ["fligner"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    # variance fligner {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N>
                    data_values = [self.data[operand[i]] for i in range(2, len(operand))]
                else:
                    # variance fligner {list|series|tuple|vector} data=<variable name 1>;<variable name 2>; ... ;<variable name N>
                    varNs = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_values = [self.data[var] for var in varNs]
                result = libsipy.base.FlignerTest(data_values)
                retR = "Statistic = %.3f; p-value = %s" % (result.statistic, result.pvalue)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    # variance fligner {dataframe|df|frame|table} wide <variable name>
                    data_values = libsipy.data_wrangler.df_extract(self.data[operand[3]], columns="all", rtype="list")
                else:
                    # variance fligner {dataframe|df|frame|table} wide data=<variable name>
                    data_values = libsipy.data_wrangler.df_extract(self.data[kwargs["data"]], columns="all", rtype="list")
                result = libsipy.base.FlignerTest(data_values)
                retR = "Statistic = %.3f; p-value = %s" % (result.statistic, result.pvalue)
        elif operand[0].lower() in ["levene"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                if "data" not in kwargs:
                    # variance levene {list|series|tuple|vector} <variable name 1> <variable name 2> ... <variable name N> [center=mean|median|trimmed]
                    data_values = [self.data[operand[i]] for i in range(2, len(operand))]
                else:
                    # variance levene {list|series|tuple|vector} data=<variable name 1>;<variable name 2>; ... ;<variable name N> [center=mean|median|trimmed]
                    varNs = [x.strip() for x in kwargs["data"].split(self.environment["separator"])]
                    data_values = [self.data[var] for var in varNs]
                result = libsipy.base.LeveneTest(data_values, center=kwargs.get("center", "mean").lower())
                retR = "Statistic = %.3f; p-value = %s" % (result.statistic, result.pvalue)
            elif data_type in ["dataframe", "df", "frame", "table"] and operand[2].lower() == "wide":
                if "data" not in kwargs:
                    # variance levene {dataframe|df|frame|table} wide <variable name> [center=mean|median|trimmed]
                    data_values = libsipy.data_wrangler.df_extract(self.data[operand[3]], columns="all", rtype="list")
                else:
                    # variance levene {dataframe|df|frame|table} wide data=<variable name> [center=mean|median|trimmed]
                    data_values = libsipy.data_wrangler.df_extract(self.data[kwargs["data"]], columns="all", rtype="list")
                result = libsipy.base.LeveneTest(data_values, center=kwargs.get("center", "mean").lower())
                retR = "Statistic = %.3f; p-value = %s" % (result.statistic, result.pvalue)
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def do_x(self, operand, kwargs):
        """!
        xxx

        Commands: 
            describe {kurtosis|kurt} data=<variable_name>

        @return: String containing results of command execution
        """
        data_values = self.data[kwargs["data"]]
        if operand[0].lower() in ["kurtosis" , "kurt"]:
            """
            describe {kurtosis|kurt} data=<variable name>

            Example:
            let x be list 2,3,4,5,6,7,8,9
            describe kurtosis data=x
            """
            envelope = self._store_structured(libsipy.python_adapters.kurtosis_structured(data_values))
            retR = "Kurtosis = %s" % self._legacy_value(envelope["summary"]["value"])
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def command_processor(self, operator, operand, kwargs):
        """
        Method to channel bytecodes operand(s) and keyward arguments, if any, into the respective bytecode processors.
        
        @param operator String: bytecode operator
        @param operand list: bytecode operand(s), if any
        @param kwargs Dictionary: bytecode operand(s) as keyword arguments, if any
        @return: String containing results of command execution
        """
        if operator == "anova": return self.do_anova(operand, kwargs)
        elif operator == "compute_effsize": return self.do_compute_effsize(operand, kwargs)
        elif operator == "correlate": return self.do_correlate(operand, kwargs)
        elif operator == "describe": return self.do_describe(operand, kwargs)
        elif operator == "environment": return self.do_environment(operand, kwargs)
        elif operator == "execute": return self.do_execute(operand, kwargs)
        elif operator == "jregress": return self.do_Julia_regression(operand, kwargs)
        elif operator == "let": return self.do_let(operand, kwargs)
        elif operator == "log": return self.do_log(operand, kwargs)
        elif operator == "mean": return self.do_mean(operand, kwargs)
        elif operator == "normality": return self.do_normality(operand, kwargs)
        elif operator == "plot": return self.do_plot(operand, kwargs)
        elif operator == "read": return self.do_read(operand, kwargs)
        elif operator == "profile": return self.do_profile(operand, kwargs)
        elif operator == "write": return self.do_write(operand, kwargs)
        elif operator == "regress": return self.do_regression(operand, kwargs)
        elif operator == "ranova": return self.do_R_anova(operand, kwargs)
        elif operator == "rregress": return self.do_R_regression(operand, kwargs)
        elif operator == "rsurvival": return self.do_R_survival(operand, kwargs)
        elif operator == "pg": return self.do_plugin(operand, kwargs)
        elif operator == "script": return self.do_script(operand, kwargs)
        elif operator == "set": return self.do_set(operand, kwargs)
        elif operator == "show": return self.do_show(operand, kwargs)
        elif operator == "systest": return self.do_systest(operand, kwargs)
        elif operator == "ttest": return self.do_ttest(operand, kwargs)
        elif operator == "variance": return self.do_variance(operand, kwargs)
        elif operator == "try": 
            print("Operator = %s" % str(operand[0]))
            print("Operand(s) = %s" % str(operand[1:]))
            print("Keyword Argument(s) = %s" % str(kwargs))
        else:
            raise UnknownCommandError("Unknown command / operation: %s" % operator)

    def interpret(self, statement):
        """!
        Method to process an input statement by either sending it to SiPy_Shell.intercept_processor() or SiPy_Shell.command_processor().
        
        @param statement String: command-line statement
        @return: String containing results of command execution
        """
        def execute(command_name, handler):
            try:
                return handler()
            except (SiPyInterpreterError, TerminationRequest):
                raise
            except Exception as error:
                raise CommandExecutionError(
                    "Command '%s' failed: %s" % (command_name, error)
                ) from error

        if isinstance(statement, str) and not statement.strip():
            return None

        command_id = str(self.count)
        self.count = self.count + 1
        previous_command_id = getattr(self, "_active_command_id", None)
        self._active_command_id = command_id
        self.history[command_id] = statement
        try:
            timing_enabled = self.environment.get("timing", False)
            start_time = time.time() if timing_enabled else None
            if not isinstance(statement, str):
                operator, operands, kwargs = parse_command(statement)

            stripped_statement = statement.strip()
            normalized_statement = stripped_statement.lower()
            intercepted = {
                "citation", "citation;", "copyright", "copyright;",
                "credits", "credits;", "license", "license;",
            }
            operator = None
            operands = []
            if is_termination_command(statement):
                raise TerminationRequest()
            elif normalized_statement in intercepted:
                retR = execute(
                    normalized_statement,
                    lambda: self.intercept_processor(normalized_statement),
                )
            elif stripped_statement.startswith("."):
                shell_command = stripped_statement[1:].strip()
                retR = execute(
                    "execute",
                    lambda: self.command_processor(
                        "execute", ["shell"], {"command": shell_command}
                    ),
                )
            else:
                operator, operands, kwargs = parse_command(statement)
                retR = execute(
                    operator,
                    lambda: self.command_processor(operator, operands, kwargs),
                )
            if (
                operator is not None
                and operator.lower() == "environment"
                and operands
                and operands[0].lower() == "load"
                and isinstance(retR, str)
                and retR.startswith("Environment loaded from ")
            ):
                command_id = str(self.count)
                self.count += 1
            self.result[command_id] = retR
            if start_time is not None:
                elapsed_time = time.time() - start_time
                print(f"The code executed in {elapsed_time:.5f} seconds")
            return retR
        finally:
            self.timestamp[command_id] = ";".join(
                [str(time.time()), str(datetime.datetime.now())]
            )
            self._active_command_id = previous_command_id

    def cmdLoop(self):
        """!
        Command-line loop executor. This runs the shell like a command-line interpreter and calls SiPy_Shell.interpret() method to process the statement/command from the command-line.
        """
        self.header()
        while True:
            statement = input("SiPy: %s %s " % (str(self.count), self.environment["prompt"])).strip() 
            if len(statement) == 0: pass
            elif statement.startswith("#"): continue
            else:
                try:
                    self.interpret(statement)
                except TerminationRequest:
                    return 0
                except SiPyInterpreterError as error:
                    print("Error: %s" % error)
            print("")

    def cmdScript(self, script):
        """!
        Script executor. This method is used to execute a script file that is passed into SiPy and calls SiPy_Shell.interpret() method to process the ordered list of commands in script.
        
        @param script List: ordered list of commands in script to execute.
        """
        script_depth = getattr(self, "_script_execution_depth", 0)
        self._script_execution_depth = script_depth + 1
        try:
            for statement in script:
                statement = statement.strip()
                print('Command #%s: %s' % (str(self.count), statement))
                try:
                    _ = self.interpret(statement)
                except TerminationRequest:
                    if script_depth:
                        raise
                    return 0
        finally:
            self._script_execution_depth = script_depth

    def runScript(self, scriptfile, operation="script_execute"):
        """!
        Function to execute script file written in SiPy language.
        
        @param scriptfile String: absolute path to SiPy script file
        @param operation String: type of operation. Allowable types are "script_execute" (execute the script), and "script_merge" (merge the scripts without execution)
        """
        supported_operations = {"script_execute", "script_merge", "script_read"}
        if operation not in supported_operations:
            raise ValueError("Unsupported script operation: %s" % operation)

        top_level_directory = os.path.dirname(os.path.abspath(scriptfile))

        def include_path_for(directive, including_file):
            parts = directive.split(None, 1)
            if not parts or parts[0] != "@include" or len(parts) != 2:
                raise ValueError(
                    "Malformed @include directive in %s: %s"
                    % (including_file, directive)
                )
            include_path = parts[1].strip()
            if len(include_path) >= 2 and include_path[0] in ('"', "'"):
                if include_path[-1] != include_path[0]:
                    raise ValueError(
                        "Malformed @include path in %s: %s"
                        % (including_file, include_path)
                    )
                include_path = include_path[1:-1]
            elif include_path.endswith(('"', "'")):
                raise ValueError(
                    "Malformed @include path in %s: %s"
                    % (including_file, include_path)
                )
            if not include_path:
                raise ValueError("Empty @include path in %s" % including_file)

            if os.path.isabs(include_path):
                return include_path

            including_directory = os.path.dirname(including_file)
            local_candidate = os.path.join(including_directory, include_path)
            if os.path.isfile(local_candidate):
                return local_candidate

            root_candidate = os.path.join(top_level_directory, include_path)
            if os.path.isfile(root_candidate):
                return root_candidate

            raise FileNotFoundError(
                "Included script not found: %s (included from %s)"
                % (local_candidate, including_file)
            )

        def process_script(current_file, active_files=None):
            if operation == "script_execute":
                print("")
                print("Reading script file: %s" % current_file)
                print("")

            active_files = [] if active_files is None else active_files
            normalized_file = os.path.normcase(os.path.realpath(current_file))
            if normalized_file in active_files:
                chain = active_files + [normalized_file]
                raise ValueError("Circular @include detected: %s" % " -> ".join(chain))

            with open(current_file, "r", encoding="utf-8-sig") as script_file:
                script = [line.strip() for line in script_file.readlines()]
            script = [
                "# Start script file: %s" % current_file
            ] + script + ["# End script file: %s" % current_file]
            active_files.append(normalized_file)
            try:
                for index, line in enumerate(script):
                    line = line.strip()
                    if line.startswith("@include"):
                        include_end = len("@include")
                        if len(line) > include_end and not line[include_end].isspace():
                            raise ValueError(
                                "Malformed @include directive in %s: %s"
                                % (current_file, line)
                            )
                        include_file = include_path_for(line, current_file)
                        script[index] = process_script(include_file, active_files)
                    else:
                        script[index] = line
                return script
            finally:
                active_files.pop()
        def flatten(container):
            for i in container:
                if isinstance(i, list) or isinstance(i, tuple):
                    for j in flatten(i):
                        yield j
                else:
                    yield i
        if operation == "script_execute":
            print("")
            print("Executing script file: %s" % scriptfile)
            print("")
            fullscript = process_script(scriptfile)
            fullscript = list(flatten(fullscript))
            fullscript = [x for x in fullscript if x != ""]
            fullscript = [x for x in fullscript 
                          if not x.strip().startswith('#')]
            execution_status = self.cmdScript(fullscript)
            if execution_status == 0:
                return 0
            return fullscript
        elif operation == "script_merge":
            fullscript = process_script(scriptfile)
            fullscript = list(flatten(fullscript))
            for line in fullscript: print(line)
            return fullscript
        elif operation == "script_read":
            print("")
            print("Reading script file: %s" % scriptfile)
            print("")
            with open(scriptfile, "r", encoding="utf-8-sig") as script_file:
                script = script_file.readlines()
            script = [x.strip() for x in script]
            for line in script: print(line)
            return script

    def do_template(self, operand, kwargs):
        """!
        Performs xxx

        Commands: 
            operator operand[0] operand[1] operand[2] operand[3] ... operand[N]

        @return: String containing results of command execution
        """
        option = operand[0].lower()
        data_type = operand[1].lower()
        if option.lower() in ["option"]:
            if data_type in ["list", "series", "tuple", "vector"]:
                data_values = [self.data[operand[i]] for i in range(2, len(operand))]
                result = libsipy.base.anova1way(data_values)
                retR = "F = %.3f; p-value = %s" % (result.statistic, result.pvalue)
            elif data_type in ["dataframe", "df", "frame", "table"]:
                pass
        else: 
            retR = "Unknown sub-operation: %s" % operand[0].lower()
        print(retR)
        return retR

    def basic_gui(self):
        """!
        Basic GUI for SiPy using FreeSimpleGUI.
        """
        try: import FreeSimpleGUI as sg
        except ImportError: print("FreeSimpleGUI cannot be imported.")
        sg.theme("DarkGreen3")
        layout = [[sg.Text("Output Window", size=(40, 1))],
                  [sg.Multiline(size=(100, 20), 
                                font=("Courier 10"), 
                                default_text=sipy_info.header + "\n", 
                                autoscroll=True, 
                                disabled=True,
                                reroute_stdout=True)],
                  [sg.Text("Enter Command:"), sg.Multiline(size=(70, 3), 
                                                        font=("Courier 10"), 
                                                        enter_submits=True, 
                                                        key="statement", 
                                                        do_not_clear=False),
                   sg.Button("SEND", button_color=(sg.YELLOWS[0], sg.BLUES[0]), bind_return_key=True),
                   sg.Button('EXIT', button_color=(sg.YELLOWS[0], sg.GREENS[0]))]]
        window_header = "SiPy: Statistics in Python [Release %s (%s)]" % (sipy_info.release_number, sipy_info.release_code_name)
        window = sg.Window(window_header, layout, 
                           font=("Helvetica 12"), 
                           icon="images/sipy_icon.ico", 
                           default_button_element_size=(8,1), 
                           use_default_focus=False, 
                           resizable=True)
        while True:
            event, value = window.read()
            if event in (sg.WIN_CLOSED, "EXIT"): break
            elif event == "SEND":
                statement = value["statement"].rstrip()
                if statement.strip().startswith("#"): 
                    print("SiPy: %s %s %s" % (str(self.count), self.environment["prompt"], statement), flush=True)
                    print("")
                elif statement.strip() != "": 
                    print("SiPy: %s %s %s" % (str(self.count), self.environment["prompt"], statement), flush=True)
                    try:
                        self.interpret(statement)
                    except TerminationRequest:
                        break
                    except SiPyInterpreterError as error:
                        print("Error: %s" % error)
                    print("")
        window.close()

def run_jupyter(cwd=os.getcwd()):
    target_dir = "sipy_kernel"
    sipy_py_path = cwd + os.sep + "sipy.py"
    custom_env = os.environ.copy()
    custom_env["SIPY_PY"] = sipy_py_path
    # Add Scripts directory to PATH for portable Python
    scripts_dir = str(Path(sys.executable).parent / "Scripts")
    custom_env["PATH"] = scripts_dir + os.pathsep + custom_env.get("PATH", "")
    print(f"Changing directory to: {target_dir}")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-e", "."], 
        cwd=target_dir, 
        check=True)
    print("Pip install complete.")
    subprocess.run(
        [str(Path(sys.executable).parent / "Scripts" / "sipy-kernel-install")], 
        cwd=target_dir, 
        env=custom_env, 
        check=True)
    print("sipy-kernel-install complete.")
    if os.name == 'posix': # Linux/macOS
        print("Launching Jupyter Lab in the background...")
        subprocess.Popen(["nohup", sys.executable, "-c", "from jupyterlab.labapp import main; main()", "--no-browser", "&"], 
                         cwd=cwd, 
                         env=custom_env, 
                         shell=True,
                         stdout=subprocess.PIPE, # Optional: pipe output to avoid cluttering current terminal
                         stderr=subprocess.PIPE)
        print("Jupyter Lab started. The original Python script will now exit.")
        print("You can find the URL/token in the terminal output or likely in nohup.out file in the sipy_kernel directory.")
    else: # Windows (might require different handling for backgrounding)
        print("Launching Jupyter Lab (Windows mode). It will block this script until closed.")
        print("Command: %s" % [sys.executable, "-c", "from jupyterlab.labapp import main; main()"])
        print("CWD: %s" % cwd)
        print("Environment (env): %s" % custom_env)
        subprocess.run([sys.executable, "-c", "from jupyterlab.labapp import main; main()"], cwd=cwd, env=custom_env)

if __name__ == "__main__":
    shell = SiPy_Shell()
    if len(sys.argv) == 1:
        shell.cmdLoop()
        sys.exit()
    elif len(sys.argv) == 2 and sys.argv[1].lower() == "bgui":
        shell.basic_gui()
        sys.exit()
    elif len(sys.argv) == 2 and sys.argv[1].lower() == "jupyter":
        run_jupyter(os.getcwd())
    elif (len(sys.argv) == 3) and (sys.argv[1].lower() == "script_execute"):
        scriptfile = os.path.abspath(sys.argv[2])
        shell.runScript(scriptfile, "script_execute")
        sys.exit()
    elif (len(sys.argv) == 3) and (sys.argv[1].lower() == "script_merge"):
        scriptfile = os.path.abspath(sys.argv[2])
        shell.runScript(scriptfile, "script_merge")
        sys.exit()
    elif (len(sys.argv) == 3) and (sys.argv[1].lower() == "script_read"):
        scriptfile = os.path.abspath(sys.argv[2])
        shell.runScript(scriptfile, "script_read")
        sys.exit()
